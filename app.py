import streamlit as st
from stt import save_audio_temp, transcribe_audio, clean_temp
from agent import extract_deadlines
import pandas as pd
from datetime import datetime


st.set_page_config(page_title="Speech→Deadlines", layout="wide")
st.title("📝 Speech-to-Deadline Extractor App")


def format_and_display_results(df: pd.DataFrame):
    """Present a readable UI for the DataFrame returned by extract_deadlines."""
    if df.empty:
        st.info("No deadlines detected in the transcription.")
        return

    df2 = df.copy()
    df2["Parsed Deadline"] = pd.to_datetime(df2["Parsed Deadline"], errors="coerce")
    df2["Due In (days)"] = (df2["Parsed Deadline"] - pd.Timestamp.now()).dt.days

    def status_of(d):
        if pd.isna(d):
            return "Unknown"
        try:
            days = (d.date() - datetime.now().date()).days
        except Exception:
            return "Unknown"
        if days < 0:
            return "OVERDUE"
        if days == 0:
            return "Due today"
        return f"Due in {days} days"

    df2["Status"] = df2["Parsed Deadline"].apply(status_of)

    df_filtered = df2[(df2["Parsed Deadline"].notna() & (df2["Parsed Deadline"].astype(str).str.strip() != "")) | (df2["Confidence"] >= 0.7)]

    df_display = df_filtered.copy()
    df_display["Parsed Deadline"] = df_display["Parsed Deadline"].dt.date.astype(str)
    df_display.loc[df_display["Parsed Deadline"] == 'NaT', "Parsed Deadline"] = ""

    preferred_cols = [c for c in ["Name", "Task", "Deadline", "Sentence"] if c in df_display.columns]

    preferred_cols = preferred_cols

    st.dataframe(df_display[preferred_cols].reset_index(drop=True), height=480)

    csv_df = df_display[[c for c in preferred_cols]]
    csv = csv_df.to_csv(index=False)
    st.download_button("Download results as CSV", csv, file_name="detected_deadlines.csv", mime="text/csv")

    st.markdown("---")
    st.subheader("Details")

    for _, row in df_filtered.iterrows():
        parsed = row["Parsed Deadline"].date().isoformat() if pd.notna(row["Parsed Deadline"]) else "(not parsed)"
        due_in = f"{int(row['Due In (days)'])} days" if pd.notna(row['Due In (days)']) else "n/a"
        with st.expander(f"{row['Task']} — {parsed}"):
            st.write("**Detected phrase:**", row["Detected Deadline"])
            st.write("**Parsed deadline:**", parsed)
            st.write("**Due in:**", due_in)
            st.write("**Sentence:**", row["Sentence"])


audio_file = st.file_uploader("Upload your audio file", type=["mp3", "wav", "m4a"])

provider = st.radio("Choose transcription backend:", ("OpenAI (cloud)", "Local (whisper/faster-whisper)"))
provider_key = "openai" if provider.startswith("OpenAI") else "local"

if audio_file and st.button("Extract Deadlines"):
    temp_path = save_audio_temp(audio_file)
    try:
        with st.spinner("Transcribing audio..."):
            text = transcribe_audio(temp_path, provider=provider_key)

        st.subheader("Transcribed Text")
        st.write(text)

        df = extract_deadlines(text)
        st.subheader("📅 Detected Deadlines")
        format_and_display_results(df)

    except Exception as exc:
        msg = str(exc)
        if any(k in msg.lower() for k in ("quota", "billing", "insufficient_quota")):
            st.error("OpenAI API billing/quota issue detected: you exceeded your quota or your account needs a payment method.")
        elif any(k in msg.lower() for k in ("invalid api key", "authentication", "not authorized")):
            st.error("Authentication problem with your OPENAI_API_KEY. Verify the key in your .env or environment.")
        else:
            st.error("An error occurred while transcribing or extracting — see details below.")
        st.write("Error details:", msg)

    finally:
        try:
            clean_temp(temp_path)
        except Exception:
            pass
