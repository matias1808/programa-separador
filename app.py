# app.py
import io
import pandas as pd
import streamlit as st

st.set_page_config(page_title="Dividir por delimitador", layout="wide")
st.title("Dividir contenido de una columna por un delimitador")
st.caption("Sube un CSV/XLSX, elige columna y delimitador; extrae el texto hasta el primer delimitador y descarga el resultado.")

# ---------- Carga de archivo ----------
uploaded = st.file_uploader("Sube tu archivo (.csv o .xlsx)", type=["csv", "xlsx"])

def read_csv_safely(file, sep_choice):
    # Intento 1: utf-8
    try:
        return pd.read_csv(file, sep=sep_choice, engine="python")
    except Exception:
        file.seek(0)
        # Intento 2: latin-1
        return pd.read_csv(file, sep=sep_choice, engine="python", encoding="latin-1", on_bad_lines="skip")

df = None
sheet_name = None

if uploaded:
    name = uploaded.name.lower()
    if name.endswith(".csv"):
        st.subheader("Opciones de lectura (CSV)")
        csv_sep = st.selectbox(
            "Separador del CSV",
            options=["auto (detectar)", ", (coma)", "; (punto y coma)", "\\t (tab)", "| (pipe)"],
            index=0,
            help="Si tu CSV no usa comas, cámbialo aquí."
        )
        if csv_sep.startswith("auto"):
            sep = None  # sniff con engine='python'
        elif csv_sep.startswith(","):
            sep = ","
        elif csv_sep.startswith(";"):
            sep = ";"
        elif csv_sep.startswith("\\t"):
            sep = "\t"
        else:
            sep = "|"

        df = read_csv_safely(uploaded, sep)
    else:
        # Excel: permitir escoger hoja
        xls = pd.ExcelFile(uploaded)
        sheet_name = st.selectbox("Selecciona la hoja (XLSX)", options=xls.sheet_names)
        df = xls.parse(sheet_name=sheet_name)

if df is not None and not df.empty:
    st.success("Archivo cargado correctamente.")
    with st.expander("Vista previa del archivo (primeras 15 filas)", expanded=False):
        st.dataframe(df.head(15), use_container_width=True)

    # ---------- Selección de columna y delimitador ----------
    st.subheader("Configuración de procesamiento")

    columnas_texto = [c for c in df.columns if df[c].dtype == "object"]
    if not columnas_texto:
        st.warning("No se encontraron columnas de texto. Aún así puedes seleccionar cualquier columna, se convertirá a texto temporalmente.")
        columnas_texto = list(df.columns)

    col_sel = st.selectbox("Columna a procesar", opciones := columnas_texto)

    col1, col2 = st.columns(2)
    with col1:
        delim_op = st.selectbox(
            "Delimitador",
            options=[". (punto)", ", (coma)", "; (punto y coma)", "@", "- (guion)", "Personalizado"],
            index=0
        )
    with col2:
        use_regex = st.checkbox("Tratar delimitador como RegEx (avanzado)", value=False,
                                help="Si se marca, el delimitador se interpretará como patrón regex.")

    if delim_op == ". (punto)":
        delimiter = "."
    elif delim_op == ", (coma)":
        delimiter = ","
    elif delim_op == "; (punto y coma)":
        delimiter = ";"
    elif delim_op == "@":
        delimiter = "@"
    elif delim_op == "- (guion)":
        delimiter = "-"
    else:
        delimiter = st.text_input("Delimitador personalizado", value=".", help="Ejemplos: '|' o '\\s+' (si usas regex).")

    col3, col4 = st.columns(2)
    with col3:
        action = st.radio("¿Dónde guardar el resultado?",
                          options=["Crear nueva columna", "Reemplazar la columna original"],
                          index=0)
    with col4:
        new_col_name = st.text_input(
            "Nombre de la nueva columna",
            value=f"{col_sel}_antes_del_delimitador"
        )

    trim_spaces = st.checkbox("Quitar espacios en blanco al inicio/fin del resultado", value=True)

    # ---------- Procesamiento ----------
    if st.button("Procesar", type="primary"):
        work = df.copy()
        # Convertir temporalmente a string para evitar errores
        serie = work[col_sel].astype("string")

        # str.split: regex=True por defecto; si queremos literal, regex=False
        # n=1 => solo primera división; .str[0] toma el texto antes del primer delimitador
        try:
            part0 = serie.str.split(pat=delimiter, n=1, regex=use_regex).str[0]
        except Exception as e:
            st.error(f"Error al dividir con el delimitador seleccionado: {e}")
            st.stop()

        if trim_spaces:
            part0 = part0.str.strip()

        if action == "Crear nueva columna":
            if new_col_name.strip() == "":
                st.error("El nombre de la nueva columna no puede estar vacío.")
                st.stop()
            work[new_col_name] = part0
        else:
            work[col_sel] = part0

        st.success("Procesamiento completado.")
        st.dataframe(work.head(20), use_container_width=True)

        # ---------- Descarga ----------
        st.subheader("Descargar resultado")
        fmt = st.radio("Formato de descarga", options=["CSV", "XLSX"], horizontal=True)

        if fmt == "CSV":
            csv_bytes = work.to_csv(index=False).encode("utf-8")
            st.download_button(
                label="⬇️ Descargar CSV",
                data=csv_bytes,
                file_name="resultado_procesado.csv",
                mime="text/csv"
            )
        else:
            buffer = io.BytesIO()
            with pd.ExcelWriter(buffer, engine="xlsxwriter") as writer:
                work.to_excel(writer, index=False, sheet_name="Resultado")
                # Ajuste de ancho de columnas (simple)
                for i, col in enumerate(work.columns):
                    width = max(12, min(50, int(work[col].astype(str).str.len().mean() + 8)))
                    writer.sheets["Resultado"].set_column(i, i, width)
            st.download_button(
                label="⬇️ Descargar XLSX",
                data=buffer.getvalue(),
                file_name="resultado_procesado.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            )

else:
    st.info("Sube un archivo para comenzar.")
