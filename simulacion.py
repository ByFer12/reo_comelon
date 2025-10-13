# simulacion.py
# (El código es idéntico a la versión anterior, solo cambia una línea clave en proceso_diario)
import simpy
import pandas as pd
import numpy as np
from collections import deque
import math

class Bodega:
    # ... (Sin cambios) ...
    def __init__(self, df_insumos, capacidad_m3):
        self.capacidad_m3 = capacidad_m3
        self.df_insumos = df_insumos.set_index('id_insumo')
        self.inventario = {insumo_id: deque() for insumo_id in self.df_insumos.index}
        self.costo_perdida_vencimiento = 0.0
        self.insumos_faltantes = {}
        self.detalle_desperdicio = {}

    def agregar_stock(self, id_insumo, cantidad, dia_actual):
        dias_caducidad = self.df_insumos.loc[id_insumo, 'dias_caducidad']
        fecha_caducidad = dia_actual + dias_caducidad
        self.inventario[id_insumo].append((cantidad, fecha_caducidad))

    def _get_stock_actual(self, id_insumo):
        return sum(cantidad for cantidad, fecha in self.inventario[id_insumo])

    def consumir_stock(self, id_insumo, cantidad_necesaria, log_eventos, dia_actual):
        stock_disponible = self._get_stock_actual(id_insumo)
        faltante = max(0, cantidad_necesaria - stock_disponible)
        if faltante > 0:
            self.insumos_faltantes[id_insumo] = self.insumos_faltantes.get(id_insumo, 0) + faltante
            nombre_insumo = self.df_insumos.loc[id_insumo, 'nombre']
            unidad = self.df_insumos.loc[id_insumo, 'unidad_medida']
            log_eventos.append({'Día': dia_actual, 'Tipo': 'Quiebre de Stock', 'Detalle': f"Faltaron {faltante:.2f} {unidad} de '{nombre_insumo}'."})
        cantidad_a_consumir = min(cantidad_necesaria, stock_disponible)
        consumido = 0
        while consumido < cantidad_a_consumir:
            if not self.inventario[id_insumo]: break
            cantidad_lote, fecha_caducidad = self.inventario[id_insumo].popleft()
            if consumido + cantidad_lote <= cantidad_a_consumir:
                consumido += cantidad_lote
            else:
                restante_a_consumir = cantidad_a_consumir - consumido
                lote_actualizado = (cantidad_lote - restante_a_consumir, fecha_caducidad)
                self.inventario[id_insumo].appendleft(lote_actualizado)
                consumido = cantidad_a_consumir
        return faltante

    def revisar_vencimientos(self, dia_actual, log_eventos):
        for id_insumo, lotes in self.inventario.items():
            lotes_no_vencidos = deque()
            while lotes:
                cantidad, fecha_caducidad = lotes.popleft()
                if fecha_caducidad < dia_actual:
                    costo_unitario = self.df_insumos.loc[id_insumo, 'costo_unitario']
                    costo_perdida = cantidad * costo_unitario
                    self.costo_perdida_vencimiento += costo_perdida
                    self.detalle_desperdicio[id_insumo] = self.detalle_desperdicio.get(id_insumo, 0) + cantidad
                    nombre_insumo = self.df_insumos.loc[id_insumo, 'nombre']
                    unidad = self.df_insumos.loc[id_insumo, 'unidad_medida']
                    log_eventos.append({'Día': dia_actual, 'Tipo': 'Vencimiento', 'Detalle': f"Vencieron {cantidad:.2f} {unidad} de '{nombre_insumo}' (Costo: Q{costo_perdida:.2f})."})
                else:
                    lotes_no_vencidos.append((cantidad, fecha_caducidad))
            self.inventario[id_insumo] = lotes_no_vencidos
    
    def calcular_ocupacion_actual(self):
        ocupacion_total = 0.0
        for id_insumo, lotes in self.inventario.items():
            stock_total = sum(cantidad for cantidad, fecha in lotes)
            volumen_unitario = self.df_insumos.loc[id_insumo, 'volumen_m3_unitario']
            ocupacion_total += stock_total * volumen_unitario
        return ocupacion_total

class EntornoSimulacion:
    def __init__(self, config):
        self.env = simpy.Environment()
        self.config = config
        self.bodega = Bodega(config['df_insumos'], config['capacidad_bodega'])
        df_recetas_nombres = config['df_recetas'].drop_duplicates(subset=['id_platillo']).set_index('id_platillo')
        self.df_menu_recetas = pd.merge(config['df_menu'], config['df_recetas'], on='id_platillo')
        self.df_menu_nombres = pd.merge(config['df_menu'], df_recetas_nombres[['nombre_platillo']], on='id_platillo')
        self.historial = []
        self.costo_total_compras = 0.0
        self.log_eventos = []
        self.stock_inicial_detalle = {}
        self.historial_demanda = []
        self.historial_menus = []
        # --- NUEVA LÍNEA: Guardar el número de días del ciclo del menú ---
        self.dias_ciclo_menu = self.df_menu_recetas['dia_mes'].nunique()

    def setup_inicial(self):
        for id_insumo, insumo in self.bodega.df_insumos.iterrows():
            # El cálculo de demanda promedio ahora usa el ciclo del menú.
            demanda_promedio_diaria = self.df_menu_recetas[self.df_menu_recetas['id_insumo'] == id_insumo]['cantidad'].sum() / self.dias_ciclo_menu * (self.config['n_reos_std'] + self.config['n_reos_plus'])
            stock_inicial = demanda_promedio_diaria * 3
            if stock_inicial > 0:
                self.bodega.agregar_stock(id_insumo, stock_inicial, 0)
                self.stock_inicial_detalle[id_insumo] = stock_inicial

    #funcion que ejecuta el modelo matematico propuesto que es el de demanda diaria que lo que hace es: Calcula el consumo total diario por insumo.
    def proceso_diario(self):
        while True:
            dia_actual_sim = int(self.env.now)
            dia_reporte = dia_actual_sim + 1

            dia_menu_a_usar = (dia_actual_sim % self.dias_ciclo_menu) + 1

            fluctuacion_reos = np.random.randint(-2, 3)
            n_reos_std_hoy = max(1, self.config['n_reos_std'] + fluctuacion_reos)
            n_reos_plus_hoy = max(0, self.config['n_reos_plus'] + fluctuacion_reos)
            
            menu_del_dia_ids = self.df_menu_recetas[self.df_menu_recetas['dia_mes'] == dia_menu_a_usar]
            menu_nombres_dia = self.df_menu_nombres[self.df_menu_nombres['dia_mes'] == dia_menu_a_usar]
            for _, row in menu_nombres_dia.iterrows():
                self.historial_menus.append({'Día': dia_reporte, 'Tipo Menú': row['tipo_menu'], 'Platillo Servido': row['nombre_platillo']})

            for tipo_comida in ["Desayuno", "Almuerzo", "Cena"]:
                menu_comida = menu_del_dia_ids[menu_del_dia_ids['tipo_comida'] == tipo_comida]
                demanda_hoy = (menu_comida.loc[menu_comida['tipo_menu'] == 'Estandar'].groupby('id_insumo')['cantidad'].sum() * n_reos_std_hoy)
                demanda_plus = (menu_comida.loc[menu_comida['tipo_menu'] == 'Plus'].groupby('id_insumo')['cantidad'].sum() * n_reos_plus_hoy)
                demanda_total_comida = demanda_hoy.add(demanda_plus, fill_value=0)

                if not demanda_total_comida.empty:
                    demanda_df = demanda_total_comida.reset_index()
                    demanda_df.columns = ['id_insumo', 'cantidad_consumida']
                    demanda_df['dia'] = dia_reporte
                    demanda_df['comida'] = tipo_comida
                    self.historial_demanda.append(demanda_df)
                    
                    for id_insumo, cantidad in demanda_total_comida.items():
                        self.bodega.consumir_stock(id_insumo, cantidad, self.log_eventos, dia_reporte)
                
                self.recolectar_metricas(dia_actual_sim, f"Post-{tipo_comida}")

            self.bodega.revisar_vencimientos(dia_reporte, self.log_eventos)
            self.recolectar_metricas(dia_actual_sim, "Fin del Día (Mantenimiento)")
            self.env.process(self.proceso_revision_inventario(dia_actual_sim))
            yield self.env.timeout(1)
    
    # ... (El resto del código es idéntico a la versión anterior. Todas las correcciones anteriores ya están aplicadas) ...
    def proceso_revision_inventario(self, dia_actual_sim):
        for id_insumo, insumo_info in self.bodega.df_insumos.iterrows():
            stock_actual = self.bodega._get_stock_actual(id_insumo)
            tiempo_entrega_base = insumo_info['tiempo_entrega_dias']
            tiempo_entrega_real = max(1, round(np.random.normal(loc=tiempo_entrega_base, scale=0.5)))
            demanda_promedio_diaria = self.df_menu_recetas[self.df_menu_recetas['id_insumo'] == id_insumo]['cantidad'].sum() / self.dias_ciclo_menu * (self.config['n_reos_std'] + self.config['n_reos_plus'])
            demanda_lead_time = demanda_promedio_diaria * tiempo_entrega_real
            stock_seguridad = demanda_lead_time * self.config['factor_rop']
            punto_de_reorden = demanda_lead_time + stock_seguridad
            if stock_actual <= punto_de_reorden:
                nivel_objetivo = punto_de_reorden * 1.5
                cantidad_a_ordenar = max(0, nivel_objetivo - stock_actual)
                if id_insumo == 8 and cantidad_a_ordenar > 0:
                    cantidad_a_ordenar = math.ceil(cantidad_a_ordenar / 60) * 60
                if cantidad_a_ordenar > 0:
                    self.env.process(self.proceso_compra(dia_actual_sim, id_insumo, cantidad_a_ordenar, tiempo_entrega_real))
        yield self.env.timeout(0)

    def proceso_compra(self, dia_pedido_sim, id_insumo, cantidad, tiempo_entrega):
        dia_pedido_reporte = dia_pedido_sim + 1
        costo_base = self.bodega.df_insumos.loc[id_insumo, 'costo_unitario']
        fluctuacion_costo = np.random.uniform(0.95, 1.05)
        costo_real = costo_base * fluctuacion_costo
        costo_total_pedido = cantidad * costo_real
        self.costo_total_compras += costo_total_pedido
        nombre_insumo = self.bodega.df_insumos.loc[id_insumo, 'nombre']
        unidad = self.bodega.df_insumos.loc[id_insumo, 'unidad_medida']
        detalle_compra = f"Pedido de {cantidad:.2f} {unidad} de '{nombre_insumo}'."
        if id_insumo == 8:
             detalle_compra += f" ({int(cantidad/60)} cajas)"
        self.log_eventos.append({'Día': dia_pedido_reporte, 'Tipo': 'Orden de Compra', 'Detalle': detalle_compra, 'Costo Pedido (Q)': costo_total_pedido, 'Llegada Estimada': dia_pedido_reporte + tiempo_entrega})
        yield self.env.timeout(tiempo_entrega)
        dia_llegada_sim = int(self.env.now)
        dia_llegada_reporte = dia_llegada_sim + 1
        volumen_llegada = self.bodega.df_insumos.loc[id_insumo, 'volumen_m3_unitario'] * cantidad
        volumen_antes = self.bodega.calcular_ocupacion_actual()
        self.bodega.agregar_stock(id_insumo, cantidad, dia_llegada_sim)
        volumen_despues = self.bodega.calcular_ocupacion_actual()
        detalle_log = (f"Llegaron {cantidad:.2f} {unidad} de '{nombre_insumo}'. " f"Volumen añadido: {volumen_llegada:.4f} m³. " f"Ocupación cambió de {volumen_antes:.2f} a {volumen_despues:.2f} m³.")
        self.log_eventos.append({'Día': dia_llegada_reporte, 'Tipo': 'Llegada de Pedido', 'Detalle': detalle_log})
        self.recolectar_metricas(dia_llegada_sim, "Post-Llegada de Pedido")

    def recolectar_metricas(self, dia_actual_sim, momento):
        dia_reporte = dia_actual_sim + 1
        ocupacion = self.bodega.calcular_ocupacion_actual()
        self.historial.append({'Día': dia_reporte, 'Momento': momento, 'Ocupación (m³)': ocupacion, 'Ocupación (%)': (ocupacion / self.config['capacidad_bodega']) * 100, 'Costo Vencimiento Acum.': self.bodega.costo_perdida_vencimiento, 'Costo Compras Acum.': self.costo_total_compras, 'Quiebres de Stock': len(self.bodega.insumos_faltantes)})

    def ejecutar(self):
        self.setup_inicial()
        volumen_inicial = self.bodega.calcular_ocupacion_actual()
        self.recolectar_metricas(-1, "Inicio del Día 1")
        self.env.process(self.proceso_diario())
        self.env.run(until=self.config['dias_a_simular'])
        df_historial = pd.DataFrame(self.historial)
        df_log = pd.DataFrame(self.log_eventos)
        df_stock_inicial = pd.DataFrame.from_dict(self.stock_inicial_detalle, orient='index', columns=['Cantidad Inicial'])
        df_stock_inicial = df_stock_inicial.merge(self.bodega.df_insumos[['nombre', 'unidad_medida']], left_index=True, right_index=True)
        df_demanda_diaria = pd.concat(self.historial_demanda, ignore_index=True) if self.historial_demanda else pd.DataFrame()
        df_menus_servidos = pd.DataFrame(self.historial_menus)
        df_desperdicio = pd.DataFrame.from_dict(self.bodega.detalle_desperdicio, orient='index', columns=['Cantidad Desperdiciada'])
        df_desperdicio = df_desperdicio.merge(self.bodega.df_insumos[['nombre', 'unidad_medida']], left_index=True, right_index=True)
        df_desperdicio = df_desperdicio[['nombre', 'Cantidad Desperdiciada', 'unidad_medida']]
        if df_historial.empty: return {}, pd.DataFrame(), pd.DataFrame(), pd.DataFrame(), pd.DataFrame(), pd.DataFrame(), pd.DataFrame(), 0
        historial_findedia = df_historial[df_historial['Momento'].str.contains("Fin del Día")]
        resultados_finales = {'costo_total': self.costo_total_compras + self.bodega.costo_perdida_vencimiento, 'costo_compras': self.costo_total_compras, 'costo_vencimiento': self.bodega.costo_perdida_vencimiento, 'total_quiebres_stock': historial_findedia['Quiebres de Stock'].sum(), 'ocupacion_promedio': historial_findedia['Ocupación (%)'].mean()}
        return resultados_finales, df_historial, df_log, df_desperdicio, df_stock_inicial, df_demanda_diaria, df_menus_servidos, volumen_inicial

def ejecutar_simulacion_wrapper(config):
    sim = EntornoSimulacion(config)
    return sim.ejecutar()