# interfaz_usuario.py
import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from simulacion import ejecutar_simulacion_wrapper
import numpy as np

st.set_page_config(layout="wide", page_title="Simulador 'El Reo Comelón'")

st.title("Sistema de Soporte a Decisiones para 'El Reo Comelón'")
st.markdown("Esta herramienta utiliza **simulación estocástica de eventos discretos** para modelar, analizar y optimizar la gestión de la bodega de alimentos.")

st.sidebar.header("Configuración de la Simulación")
st.sidebar.subheader("1. Datos de Insumos")
st.sidebar.info("Puedes editar los costos y tiempos de entrega directamente en la tabla.")
archivo_insumos = st.sidebar.file_uploader("Opcional: Cargar Insumos (insumos.csv)", type="csv")
if archivo_insumos:
    df_insumos_base = pd.read_csv(archivo_insumos)
else:
    # Carga el archivo de insumos completo por defecto.
    df_insumos_base = pd.read_csv('datos/insumos.csv')
df_insumos_editado = st.sidebar.data_editor(
    df_insumos_base, num_rows="dynamic",
    column_config={"costo_unitario": st.column_config.NumberColumn("Costo (Q)", format="%.2f"), "tiempo_entrega_dias": st.column_config.NumberColumn("Entrega (días)")}
)

st.sidebar.subheader("2. Cargar Archivos de Operación")
archivo_recetas = st.sidebar.file_uploader("Recetario de Platillos (recetas.csv)", type="csv")
archivo_menu = st.sidebar.file_uploader("Planificador de Menú (menu_mensual.csv)", type="csv")

archivos_validos = False
if archivo_recetas and archivo_menu:
    try:
        df_recetas = pd.read_csv(archivo_recetas)
        df_menu = pd.read_csv(archivo_menu)
        df_recetas.columns = df_recetas.columns.str.strip()
        df_menu.columns = df_menu.columns.str.strip()
        if 'id_platillo' in df_recetas.columns and 'id_platillo' in df_menu.columns:
            st.sidebar.success("Archivos de operación cargados y validados.")
            archivos_validos = True
        else:
            st.sidebar.error("Verifica que los archivos de recetas y menú contengan 'id_platillo'.")
    except Exception as e:
        st.sidebar.error(f"Error procesando archivos: {e}")

if archivos_validos:
    st.sidebar.subheader("3. Parámetros de Simulación")
    # --- CORRECCIÓN CRÍTICA: Lógica del presupuesto simplificada ---
    presupuesto_total_periodo = st.sidebar.number_input("Presupuesto para el Periodo Simulado (Q)", min_value=1000, value=70000)
    
    capacidad_bodega_base = st.sidebar.number_input("Capacidad Bodega Actual (m³)", min_value=10.0, value=100.0)
    dias_a_simular = st.sidebar.number_input("Días a simular", min_value=1, max_value=365*2, value=60, help="Define la duración total del periodo a simular.")
    n_reos_std = st.sidebar.number_input("Número de Reos (Estándar)", min_value=1, value=350)
    n_reos_plus = st.sidebar.number_input("Número de Reos (Plus)", min_value=0, value=50)
    factor_rop = st.sidebar.slider(
        "Factor de Stock de Seguridad", 0.1, 2.0, 0.5, 0.1,
        help="Controla el 'colchón' de inventario. Un valor bajo ahorra costos pero aumenta el riesgo de faltantes. Un valor alto es más seguro pero aumenta el riesgo de vencimiento."
    )
    
    if st.button("🚀 Ejecutar Simulación Avanzada"):
        costo_alquiler_adicional = 5000.0
        config_base = {'dias_a_simular': dias_a_simular, 'n_reos_std': n_reos_std, 'n_reos_plus': n_reos_plus, 'df_insumos': df_insumos_editado.copy(), 'df_recetas': df_recetas.copy(), 'df_menu': df_menu.copy(), 'factor_rop': factor_rop}

        with st.spinner("Simulando Escenario 1: Bodega Actual..."):
            config_esc1 = {**config_base, 'capacidad_bodega': capacidad_bodega_base}
            res1, hist1, log1, desperdicio1, stock_inicial1, demanda1, menus1, vol_inicial1 = ejecutar_simulacion_wrapper(config_esc1)

        capacidad_esc2 = capacidad_bodega_base * 1.65
        costo_total_alquiler = (costo_alquiler_adicional / 30) * dias_a_simular
        with st.spinner(f"Simulando Escenario 2: Bodega Ampliada..."):
            config_esc2 = {**config_base, 'capacidad_bodega': capacidad_esc2}
            res2, hist2, log2, desperdicio2, stock_inicial2, demanda2, menus2, vol_inicial2 = ejecutar_simulacion_wrapper(config_esc2)
        res2['costo_total'] += costo_total_alquiler

        st.header("Resumen del Estado Inicial y Parámetros")
        with st.expander("Ver Parámetros y Estado Inicial de la Simulación", expanded=True):
            col1, col2, col3 = st.columns(3)
            with col1:
                st.subheader("Parámetros Utilizados")
                st.metric("Días Simulados", dias_a_simular)
                st.metric("Presupuesto del Periodo", f"Q {presupuesto_total_periodo:,.2f}")
                st.metric("Reos Base (Estándar + Plus)", f"{n_reos_std} + {n_reos_plus} = {n_reos_std + n_reos_plus}")
                st.metric("Factor Stock de Seguridad", f"{factor_rop:.2f}")
            with col2:
                st.subheader("Estado Inicial Bodega")
                st.metric("Capacidad Total", f"{capacidad_bodega_base:.2f} m³")
                st.metric("Volumen Ocupado Inicial", f"{vol_inicial1:.2f} m³ ({(vol_inicial1/capacidad_bodega_base)*100:.2f}%)")
                st.metric("Espacio Libre Inicial", f"{capacidad_bodega_base - vol_inicial1:.2f} m³")
            with col3:
                st.subheader("Inventario al Inicio del Día 1")
                st.dataframe(stock_inicial1.style.format({'Cantidad Inicial': '{:.2f}'}))

        st.header("Tabla Comparativa Detallada")
        df_comparativo = pd.DataFrame({'Métrica': ["**Costo Total Operativo (Q)**", "Costo de Compras (Q)", "Costo por Desperdicio (Q)", "**Ahorro vs Presupuesto (Q)**", "Total de Quiebres de Stock", "Ocupación Promedio (%)"], 'Escenario 1 (Actual)': [f"{res1['costo_total']:,.2f}", f"{res1['costo_compras']:,.2f}", f"{res1['costo_vencimiento']:,.2f}", f"{presupuesto_total_periodo - res1['costo_compras']:,.2f}", f"{res1['total_quiebres_stock']}", f"{res1['ocupacion_promedio']:.2f}%"], 'Escenario 2 (Ampliada)': [f"{res2['costo_total']:,.2f}", f"{res2['costo_compras']:,.2f}", f"{res2['costo_vencimiento']:,.2f}", f"{presupuesto_total_periodo - res2['costo_compras']:,.2f}", f"{res2['total_quiebres_stock']}", f"{res2['ocupacion_promedio']:.2f}%"]})
        st.table(df_comparativo.set_index('Métrica'))
        
        st.header("Conclusión y Recomendación")
        diferencia_costo = res1['costo_total'] - res2['costo_total']
        dias_sobre_90_porciento = hist1[hist1['Ocupación (%)'] > 90]['Día'].nunique()
        if diferencia_costo > 0:
            st.success(f"**Recomendación: Ampliar la bodega.** Se proyecta un **ahorro de Q {diferencia_costo:,.2f}** en el costo operativo total.")
        elif dias_sobre_90_porciento > 5:
            st.warning(f"**Recomendación: Considerar seriamente la ampliación.** Aunque no representa un ahorro directo (pérdida de Q {-diferencia_costo:,.2f}), la bodega actual superó el 90% de su capacidad en **{dias_sobre_90_porciento} días distintos**. La ampliación es necesaria para mitigar el riesgo operativo y logístico.")
        else:
            st.error(f"**Recomendación: No ampliar la bodega.** La ampliación representaría un **costo adicional de Q {-diferencia_costo:,.2f}** y no parece haber una necesidad crítica de espacio.")
        
        st.header("Reportes Detallados")
        # --- CAMBIO: Se reintroduce el reporte de consumo diario ---
        tab_list = ["📊 Gráficos de Evolución", "🔎 Análisis de Bodega Intra-Día", "📉 Reporte de Consumo Diario", "🍽️ Análisis de Menús", "🗑️ Reporte de Desperdicios", "🗒️ Log de Eventos"]
        tabs = st.tabs(tab_list)

        with tabs[0]: # Gráficos
            # ... (Lógica de gráficos sin cambios) ...
            st.info("Estos gráficos muestran el estado en cada momento clave para una vista detallada. La línea del presupuesto se compara con el costo de compras.")
            hist1_findedia = hist1[hist1['Momento'].str.contains("Fin del Día")]
            hist2_findedia = hist2[hist2['Momento'].str.contains("Fin del Día")]
            st.subheader("Costos de Compras Acumulados vs. Presupuesto")
            fig_costos = go.Figure()
            costo_compras_esc1 = hist1_findedia['Costo Compras Acum.']
            costo_compras_esc2 = hist2_findedia['Costo Compras Acum.']
            budget_line_color = '#FF5733'
            sobrepaso_idx1 = costo_compras_esc1[costo_compras_esc1 > presupuesto_total_periodo].first_valid_index()
            if sobrepaso_idx1 is not None:
                fig_costos.add_trace(go.Scatter(x=hist1_findedia.loc[:sobrepaso_idx1, 'Día'], y=costo_compras_esc1.loc[:sobrepaso_idx1], mode='lines', name='Escenario 1', line=dict(color='royalblue')))
                fig_costos.add_trace(go.Scatter(x=hist1_findedia.loc[sobrepaso_idx1:, 'Día'], y=costo_compras_esc1.loc[sobrepaso_idx1:], mode='lines', name='Esc. 1 (Sobre Presupuesto)', line=dict(color=budget_line_color)))
            else:
                fig_costos.add_trace(go.Scatter(x=hist1_findedia['Día'], y=costo_compras_esc1, mode='lines', name='Escenario 1', line=dict(color='royalblue')))
            sobrepaso_idx2 = costo_compras_esc2[costo_compras_esc2 > presupuesto_total_periodo].first_valid_index()
            if sobrepaso_idx2 is not None:
                fig_costos.add_trace(go.Scatter(x=hist2_findedia.loc[:sobrepaso_idx2, 'Día'], y=costo_compras_esc2.loc[:sobrepaso_idx2], mode='lines', name='Escenario 2', line=dict(color='skyblue')))
                fig_costos.add_trace(go.Scatter(x=hist2_findedia.loc[sobrepaso_idx2:, 'Día'], y=costo_compras_esc2.loc[sobrepaso_idx2:], mode='lines', name='Esc. 2 (Sobre Presupuesto)', line=dict(color=budget_line_color, dash='dash')))
            else:
                fig_costos.add_trace(go.Scatter(x=hist2_findedia['Día'], y=costo_compras_esc2, mode='lines', name='Escenario 2', line=dict(color='skyblue')))
            fig_costos.add_hline(y=presupuesto_total_periodo, line_dash="dot", annotation_text="Límite de Presupuesto", annotation_position="bottom right")
            fig_costos.update_layout(xaxis_title='Día de Simulación', yaxis_title='Costo de Compras Acumulado (Q)')
            st.plotly_chart(fig_costos, use_container_width=True)
            st.subheader("Ocupación de la Bodega (Evolución Detallada)")
            fig_ocupacion = go.Figure()
            fig_ocupacion.add_trace(go.Scatter(x=hist1['Día'], y=hist1['Ocupación (%)'], mode='lines', name='Escenario 1', text=hist1['Momento']))
            fig_ocupacion.add_trace(go.Scatter(x=hist2['Día'], y=hist2['Ocupación (%)'], mode='lines', name='Escenario 2', text=hist2['Momento']))
            fig_ocupacion.update_layout(xaxis_title='Día de Simulación', yaxis_title='Ocupación de Bodega (%)')
            st.plotly_chart(fig_ocupacion, use_container_width=True)

        with tabs[1]: # Análisis Intra-Día
            st.subheader("Fluctuación del Volumen de la Bodega Durante el Día")
            st.info("Esta tabla muestra el estado detallado de la bodega en momentos clave de cada día.")
            for escenario_nombre, hist_df, cap in [("Escenario 1", hist1, capacidad_bodega_base), ("Escenario 2", hist2, capacidad_esc2)]:
                with st.expander(f"Ver detalle para {escenario_nombre}"):
                    hist_df_styled = hist_df.copy()
                    hist_df_styled['Espacio Libre (m³)'] = cap - hist_df_styled['Ocupación (m³)']
                    st.dataframe(hist_df_styled[['Día', 'Momento', 'Ocupación (m³)', 'Ocupación (%)', 'Espacio Libre (m³)']], column_config={"Ocupación (m³)": st.column_config.NumberColumn(format="%.3f m³"), "Ocupación (%)": st.column_config.ProgressColumn(format="%.2f%%", min_value=0, max_value=100), "Espacio Libre (m³)": st.column_config.NumberColumn(format="%.3f m³")})
        
        with tabs[2]: # Consumo Diario
            st.subheader("Consumo Detallado de Insumos por Día y Comida")
            demanda1_merged = demanda1.merge(df_insumos_editado[['id_insumo', 'nombre', 'unidad_medida']], on='id_insumo')
            demanda2_merged = demanda2.merge(df_insumos_editado[['id_insumo', 'nombre', 'unidad_medida']], on='id_insumo')
            col1, col2 = st.columns(2)
            with col1:
                st.write("**Escenario 1**")
                st.dataframe(demanda1_merged[['dia', 'comida', 'nombre', 'cantidad_consumida', 'unidad_medida']].rename(columns={'dia':'Día', 'comida':'Comida', 'nombre':'Insumo', 'cantidad_consumida':'Cantidad', 'unidad_medida':'Unidad'}).style.format({'Cantidad': '{:.2f}'}))
            with col2:
                st.write("**Escenario 2**")
                st.dataframe(demanda2_merged[['dia', 'comida', 'nombre', 'cantidad_consumida', 'unidad_medida']].rename(columns={'dia':'Día', 'comida':'Comida', 'nombre':'Insumo', 'cantidad_consumida':'Cantidad', 'unidad_medida':'Unidad'}).style.format({'Cantidad': '{:.2f}'}))
        
        with tabs[3]: # Menús
            st.subheader("Reporte de Menús Servidos")
            col1, col2 = st.columns(2)
            for i, (escenario_nombre, menus_df) in enumerate([("Escenario 1", menus1), ("Escenario 2", menus2)]):
                with (col1 if i == 0 else col2):
                    st.write(f"**{escenario_nombre}**")
                    if not menus_df.empty:
                        st.write("Resumen de Platillos Servidos (Total)")
                        resumen_platillos = menus_df['Platillo Servido'].value_counts().reset_index()
                        resumen_platillos.columns = ['Platillo', 'Veces Servido']
                        st.bar_chart(resumen_platillos, x='Platillo', y='Veces Servido')
                        with st.expander("Ver detalle diario de menús"):
                            st.dataframe(menus_df)
                    else:
                        st.info("No se sirvieron menús.")
        
        with tabs[4]: # Desperdicios
            st.subheader("Resumen de Desperdicios por Producto")
            col1, col2 = st.columns(2)
            with col1:
                st.write("**Escenario 1**"); st.dataframe(desperdicio1.style.format({'Cantidad Desperdiciada': '{:.2f}'}))
            with col2:
                st.write("**Escenario 2**"); st.dataframe(desperdicio2.style.format({'Cantidad Desperdiciada': '{:.2f}'}))
        
        with tabs[5]: # Log de Eventos
            st.subheader("Log Detallado de Todos los Eventos")
            col1, col2 = st.columns(2)
            with col1:
                st.write("**Escenario 1**"); st.dataframe(log1, height=400)
            with col2:
                st.write("**Escenario 2**"); st.dataframe(log2, height=400)
else:
    if not (archivo_recetas and archivo_menu):
        st.info("Por favor, carga los archivos de **Recetas** y **Menú** en la barra lateral para activar la simulación.")