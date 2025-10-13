# main.py
"""
Punto de entrada principal para ejecutar la simulación y generar resultados.
"""
import simpy
import pandas as pd
from collections import defaultdict

# Importar nuestros propios módulos
import config
from components import Bodega
from simulation import proceso_diario

def cargar_y_preparar_datos():
    insumos_df = pd.read_csv('datos/insumos.csv', index_col='NombreInsumo')
    menu_df = pd.read_csv('datos/menu_mensual.csv', index_col='Dia')
    recetas_df = pd.read_csv('datos/recetas.csv')
    recetas_dict = defaultdict(dict)
    for _, row in recetas_df.iterrows():
        recetas_dict[row['NombrePlatillo']][row['NombreInsumo']] = row['CantidadPorReo_kg']
    print("Archivos CSV cargados y procesados.")
    return insumos_df, menu_df, recetas_dict

def poblar_inventario_inicial(bodega, datos_insumos):
    """
    MEJORA: Añade un stock inicial a la bodega para evitar faltantes al principio.
    """
    print("\n--- Poblando inventario inicial ---")
    for insumo in datos_insumos.index:
        cantidad_inicial = datos_insumos.loc[insumo, 'PuntoReorden_kg']
        bodega.agregar_lote(insumo, cantidad_inicial)
    print("--- Inventario inicial cargado ---\n")


if __name__ == '__main__':
    # --- Cargar Datos ---
    datos_insumos, datos_menu, datos_recetas = cargar_y_preparar_datos()
    
    # --- Inicialización del Entorno y Componentes ---
    print("\n--- 🚀 INICIANDO SIMULACIÓN 'EL REO COMELÓN' ---")
    env = simpy.rt.RealtimeEnvironment(factor=config.SEGUNDOS_REALES_POR_DIA_SIMULADO, strict=False)
    
    bodega = Bodega(env, config.CAPACIDAD_BODEGA_M3, datos_insumos)
    
    # --- Poblar inventario inicial antes de empezar ---
    poblar_inventario_inicial(bodega, datos_insumos)
    
    # --- Iniciar el Proceso Principal ---
    env.process(proceso_diario(
        env, bodega, datos_menu, datos_recetas, datos_insumos,
        config.NUMERO_REOS, config.DURACION_SIMULACION_DIAS
    ))
    
    # --- Ejecución ---
    env.run()
    
    # --- Reporte Final ---
    print("\n--- SIMULACIÓN FINALIZADA ---")
    costo_operativo = bodega.costo_total_compras + bodega.costo_total_desperdicio + config.COSTO_ALQUILER_MENSUAL
    print(f"Costo total de compras: {bodega.costo_total_compras:.2f}€")
    print(f"Costo total de desperdicio: {bodega.costo_total_desperdicio:.2f}€")
    print(f"Costo de alquiler: {config.COSTO_ALQUILER_MENSUAL:.2f}€")
    print(f"-------------------------------------------")
    print(f"COSTO OPERATIVO TOTAL: {costo_operativo:.2f}€")
    print(f"Total de días con faltantes de stock: {bodega.total_faltantes}")