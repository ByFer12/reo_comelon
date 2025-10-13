# components.py
"""
Contiene las clases que modelan los componentes del sistema, como la Bodega.
"""
from collections import defaultdict

class Bodega:
    def __init__(self, env, capacidad_total_m3, datos_insumos):
        self.env = env
        self.datos_insumos = datos_insumos
        self.capacidad_total_m3 = capacidad_total_m3
        self.espacio_ocupado_m3 = 0.0
        self.inventario = defaultdict(list)
        self.pedidos_en_curso = defaultdict(float)
        self.costo_total_compras = 0.0
        self.costo_total_desperdicio = 0.0
        self.total_faltantes = 0

        self.datos_reporte = defaultdict(list)

    def agregar_lote(self, insumo_nombre, cantidad_kg):
        espacio_requerido = self.datos_insumos.loc[insumo_nombre, 'EspacioPorKg_m3'] * cantidad_kg
        
        if self.espacio_ocupado_m3 + espacio_requerido > self.capacidad_total_m3:
            print(f"Día {self.env.now:.0f}: ADVERTENCIA: No hay espacio para {cantidad_kg:.2f}kg de {insumo_nombre}. Pedido rechazado.")
            return

        self.espacio_ocupado_m3 += espacio_requerido
        vida_util = self.datos_insumos.loc[insumo_nombre, 'VidaUtil_dias']
        fecha_caducidad = self.env.now + vida_util
        
        nuevo_lote = {'cantidad_kg': cantidad_kg, 'fecha_caducidad': fecha_caducidad}
        self.inventario[insumo_nombre].append(nuevo_lote)
        self.inventario[insumo_nombre].sort(key=lambda lote: lote['fecha_caducidad'])
        
        costo_compra = self.datos_insumos.loc[insumo_nombre, 'CostoPorKg'] * cantidad_kg
        self.costo_total_compras += costo_compra

        print(f"Día {self.env.now:.0f}: Recibido {cantidad_kg:.2f}kg de {insumo_nombre} (Caduca Día {fecha_caducidad:.0f}).")

    def revisar_vencimiento(self):
        for insumo, lotes in self.inventario.items():
            lotes_no_vencidos = []
            for lote in lotes:
                if lote['fecha_caducidad'] < self.env.now:
                    cantidad_perdida = lote['cantidad_kg']
                    costo_perdida = self.datos_insumos.loc[insumo, 'CostoPorKg'] * cantidad_perdida
                    espacio_liberado = self.datos_insumos.loc[insumo, 'EspacioPorKg_m3'] * cantidad_perdida
                    
                    self.espacio_ocupado_m3 -= espacio_liberado
                    self.costo_total_desperdicio += costo_perdida
                    
                    print(f"Día {self.env.now:.0f}: ❌ DESPERDICIO de {cantidad_perdida:.2f}kg de {insumo} (Costo: {costo_perdida:.2f}€).")
                else:
                    lotes_no_vencidos.append(lote)
            self.inventario[insumo] = lotes_no_vencidos

    def consumir_insumos(self, demanda_diaria):
        for insumo, cantidad_requerida in demanda_diaria.items():
            stock_actual = sum(lote['cantidad_kg'] for lote in self.inventario[insumo])
            if stock_actual < cantidad_requerida:
                print(f"Día {self.env.now:.0f}: 🔥 FALTANTE DE STOCK. Se necesitan {cantidad_requerida:.2f}kg de {insumo}, pero solo hay {stock_actual:.2f}kg.")
                self.total_faltantes += 1
                return False

        for insumo, cantidad_requerida in demanda_diaria.items():
            cantidad_a_consumir = cantidad_requerida
            lotes_actualizados = []
            for lote in self.inventario[insumo]:
                if cantidad_a_consumir <= 0:
                    lotes_actualizados.append(lote)
                    continue
                
                consumo_de_lote = min(lote['cantidad_kg'], cantidad_a_consumir)
                lote['cantidad_kg'] -= consumo_de_lote
                cantidad_a_consumir -= consumo_de_lote
                
                espacio_liberado = self.datos_insumos.loc[insumo, 'EspacioPorKg_m3'] * consumo_de_lote
                self.espacio_ocupado_m3 -= espacio_liberado
                
                if lote['cantidad_kg'] > 1e-6:
                    lotes_actualizados.append(lote)
            self.inventario[insumo] = lotes_actualizados
        return True

    def generar_pedido_si_necesario(self, insumo_nombre, proceso_llegada):
        stock_actual = sum(lote['cantidad_kg'] for lote in self.inventario[insumo_nombre])
        stock_en_camino = self.pedidos_en_curso[insumo_nombre]
        punto_reorden = self.datos_insumos.loc[insumo_nombre, 'PuntoReorden_kg']

        if stock_actual + stock_en_camino < punto_reorden:
            cantidad_orden = self.datos_insumos.loc[insumo_nombre, 'CantidadOrden_kg']
            self.pedidos_en_curso[insumo_nombre] += cantidad_orden
            
            print(f"Día {self.env.now:.0f}: 🛒 Stock de {insumo_nombre} ({stock_actual:.2f}kg) bajo. Pidiendo {cantidad_orden}kg.")
            self.env.process(proceso_llegada(self.env, self, insumo_nombre, cantidad_orden))
        
    def reportar_estado_diario(self):
        self.datos_reporte["dia"].append(self.env.now)
        self.datos_reporte["espacio_ocupado"].append(self.espacio_ocupado_m3)
        self.datos_reporte["costo_compras_acumulado"].append(self.costo_total_compras)
        self.datos_reporte["costo_desperdicio_acumulado"].append(self.costo_total_desperdicio)
        self.datos_reporte["faltantes_acumulado"].append(self.total_faltantes)