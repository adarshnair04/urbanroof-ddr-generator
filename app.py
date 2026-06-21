import streamlit as st
import os
import tempfile
import json

from pdf_processor import process_pdf_for_vision
from llm_client import generate_ddr_json, validate_ddr_schema
from report_generator import create_ddr_pdf

# ── Page config ────────────────────────────────────────────────────────────
st.set_page_config(page_title="UrbanRoof DDR Generator", layout="wide")

st.title("🏗️ AI-Powered DDR Generator")
st.markdown(
    "Upload the **Inspection Report** and **Thermal Report** to generate "
    "a structured Detailed Diagnostic Report using Claude multimodal AI."
)

# ── Sidebar ────────────────────────────────────────────────────────────────
st.sidebar.header("Configuration")
st.sidebar.markdown("Powered by **Claude Sonnet** multimodal vision.")
api_key = st.sidebar.text_input("Anthropic API Key", type="password")

if not api_key:
    st.sidebar.warning("Enter your API key to proceed.")

# ── File uploads ───────────────────────────────────────────────────────────
col1, col2 = st.columns(2)

with col1:
    st.subheader("1. Inspection Report")
    inspection_file = st.file_uploader("Upload (PDF)", type=["pdf"], key="insp")

with col2:
    st.subheader("2. Thermal Report")
    thermal_file = st.file_uploader("Upload (PDF)", type=["pdf"], key="therm")

# ── Generation ─────────────────────────────────────────────────────────────
if st.button("⚙️ Generate DDR", type="primary", use_container_width=True):

    if not api_key:
        st.error("API Key is missing. Add it in the sidebar.")
        st.stop()

    if not inspection_file or not thermal_file:
        st.error("Please upload both the Inspection Report and Thermal Report.")
        st.stop()

    # Write uploads to temp files so pdf2image can read them from disk
    with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as f:
        f.write(inspection_file.read())
        insp_path = f.name

    with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as f:
        f.write(thermal_file.read())
        therm_path = f.name

    # Output PDF also gets a temp path; we read it into memory before cleanup
    out_pdf_path = tempfile.mktemp(suffix=".pdf")
    pdf_bytes = None
    ddr_result = None

    try:
        with st.spinner("Step 1/3 — Extracting pages for visual reasoning..."):
            inspection_payload = process_pdf_for_vision(insp_path, "inspection")
            thermal_payload    = process_pdf_for_vision(therm_path, "thermal")

        if not inspection_payload:
            st.error("Failed to process the Inspection PDF. Check it isn't password-protected.")
            st.stop()

        if not thermal_payload:
            st.error("Failed to process the Thermal PDF. Check it isn't password-protected.")
            st.stop()

        with st.spinner("Step 2/3 — Running multimodal fusion with Claude..."):
            ddr_result = generate_ddr_json(api_key, inspection_payload, thermal_payload)

        if not ddr_result:
            st.error("Claude returned an invalid response. Check the console for details.")
            st.stop()

        is_valid = validate_ddr_schema(ddr_result)

        if not is_valid:
            st.error(
                "The AI response failed schema validation — one or more required "
                "sections are missing. See console for which key is absent."
            )
            with st.expander("View raw AI output"):
                st.json(ddr_result)
            st.stop()

        with st.spinner("Step 3/3 — Compiling PDF with inline thermal images..."):
            create_ddr_pdf(ddr_result, therm_path, output_filename=out_pdf_path)

            # ✅ Read PDF into memory BEFORE the finally block deletes the file
            with open(out_pdf_path, "rb") as f:
                pdf_bytes = f.read()

    finally:
        # Clean up all temp files regardless of success or failure
        for path in [insp_path, therm_path, out_pdf_path]:
            try:
                if path and os.path.exists(path):
                    os.remove(path)
            except OSError:
                pass

    # ── Results (rendered after finally so UI is clean) ────────────────────
    if ddr_result and is_valid:
        st.success("✅ DDR Successfully Generated and Validated!")

        # Summary cards
        c1, c2, c3 = st.columns(3)
        obs_count = len(ddr_result.get("area_wise_observations", []))
        severity  = ddr_result.get("severity_assessment", "—")[:30]
        actions   = len(ddr_result.get("recommended_actions", []))
        c1.metric("Areas Inspected", obs_count)
        c2.metric("Overall Severity", severity)
        c3.metric("Recommended Actions", actions)

        st.divider()

        # JSON viewer
        with st.expander("📋 View Full DDR JSON", expanded=False):
            st.json(ddr_result)

        # Downloads
        dl_col1, dl_col2 = st.columns(2)

        with dl_col1:
            st.download_button(
                label="⬇️ Download Raw JSON",
                file_name="ddr_output.json",
                mime="application/json",
                data=json.dumps(ddr_result, indent=2),
                use_container_width=True,
            )

        with dl_col2:
            if pdf_bytes:
                st.download_button(
                    label="⬇️ Download Final DDR (PDF)",
                    file_name="Final_Diagnostic_Report.pdf",
                    mime="application/pdf",
                    data=pdf_bytes,
                    type="primary",
                    use_container_width=True,
                )