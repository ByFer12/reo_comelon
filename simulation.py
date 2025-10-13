# simulation.py
"""
Contiene la lógica de los procesos de la simulación (SimPy).
"""
from collections import defaultdict

def proceso_llegada_pedido(env, bodega, insumo_nombre, cantidad_kg):
    tiempo_entrega = bodega.datos_insumos.loc[insumo_nombre, 'TiempoEntrega_dias']
    yield env.timeout(tiempo_entrega)
    
    bodega.agregar_lote(insumo_nombre, cantidad_kg)
    bodega.pedidos_en_curso[insumo_nombre] -= cantidad_kg

def proceso_diario(env, bodega, menu, recetas, insumos_data, num_reos, duracion_dias):
    """
    Motor principal que se ejecuta cada día. Ahora usa un bucle 'for' para evitar el error.
    """
    for dia_actual in range(1, duracion_dias + 1):
        print(f"\n----- DÍA {env.now:.0f} -----")
        
        bodega.revisar_vencimiento()

        demanda_diaria = defaultdict(float)
        # Asegurarnos que el día actual existe en el índice del menú
        if dia_actual in menu.index:
            menu_del_dia = menu.loc[dia_actual]
            for tiempo_comida in ['Desayuno', 'Almuerzo', 'Cena']:
                platillo = menu_del_dia[tiempo_comida]
                if platillo in recetas:
                    for insumo, cant_por_reo in recetas[platillo].items():
                        demanda_diaria[insumo] += cant_por_reo * num_reos
        
        consumo_exitoso = bodega.consumir_insumos(demanda_diaria)
        if consumo_exitoso and demanda_diaria:
            # CORRECCIÓN: Se reemplazó self.env por env
            print(f"Día {env.now:.0f}:  Consumo de insumos del día realizado con éxito.")
        
        for insumo in insumos_data.index:
            bodega.generar_pedido_si_necesario(insumo, proceso_llegada_pedido)

        bodega.reportar_estado_diario()
        
        yield env.timeout(1)