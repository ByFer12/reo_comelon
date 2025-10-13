# config.py
"""
Archivo de configuración para los parámetros de la simulación.
"""

# --- Parámetros Generales de la Simulación ---
DURACION_SIMULACION_DIAS = 30
NUMERO_REOS = 200

# --- Parámetros del Escenario 1: Bodega Actual ---
CAPACIDAD_BODEGA_M3 = 100
COSTO_ALQUILER_MENSUAL = 0

# --- Parámetros del Escenario 2: Bodega Ampliada (los usaremos más adelante) ---
# CAPACIDAD_BODEGA_M3 = 165  # 100 * 1.65
# COSTO_ALQUILER_MENSUAL = 500

# --- Parámetros de Ejecución ---
# Velocidad de la simulación en tiempo real.
# Factor 1.0 = 1 segundo de simulación es 1 segundo real.
# Factor 0.1 = 1 segundo de simulación es 0.1 segundos reales (más rápido).
# Aquí, 1 día de simulación tardará 0.5 segundos en la vida real.
SEGUNDOS_REALES_POR_DIA_SIMULADO = 0.5