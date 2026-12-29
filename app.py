import gradio as gr
from dotenv import load_dotenv

from trustlens.assessment import Assessment, new_assessment
from trustlens.evidence import ingest_many, save_assessment

load_dotenv()

APP_TITLE = "TRUSTLENS AI"
APP_DESCRIPTION = (
    "Independent AI assurance and due diligence. "
    "Assess governance evidence, security posture and observed behaviour."
)
EVIDENCE_HEADERS = ["Evidence ID", "File", "Type", "Category", "Confidence", "Pages", "Words"]
DETAIL_HEADERS = ["File", "Matched phrases", "Uploaded (UTC)", "SHA-256"]
PASSAGE_HEADERS = ["Passage ID", "Source", "Text"]


# ---------- Day 1: assessment intake ----------


def describe_assessment(assessment: Assessment) -> str:
    return (
        f"### Assessment workspace created\n"
        f"- **Product:** {assessment.product_name}\n"
        f"- **Assessment type:** {assessment.assessment_type}\n"
        f"- **Business use:** {assessment.business_use}\n"
        f"- **Scope:** Authorisation confirmed\n"
        f"- **Assessment ID:** {assessment.assessment_id}\n\n"
        "**Current status:** Ready for documents. Open the **Evidence** tab to upload them. "
        "Governance and security engines will be added in subsequent development milestones."
    )


def create_assessment(
    product_name: str,
    assessment_type: str,
    business_use: str,
    scope_confirmed: bool,
):
    """Same inputs and text output as the Day 1 starter version."""
    try:
        return describe_assessment(
            new_assessment(product_name, assessment_type, business_use, scope_confirmed)
        )
    except ValueError as error:
        return str(error)


def start_assessment(product_name, assessment_type, business_use, scope_confirmed):
    """Create the assessment, remember it, and clear the Evidence tab."""
    try:
        assessment = new_assessment(product_name, assessment_type, business_use, scope_confirmed)
    except ValueError as error:
        # Show the problem and leave any current assessment untouched.
        return str(error), *[gr.skip()] * 8
    return describe_assessment(assessment), assessment, [], None, "", [], [], [], None


# ---------- Day 1: evidence ingestion ----------


def process_evidence(files, assessment, bundles):
    """Read the uploaded files and show what was found."""
    if assessment is None:
        raise gr.Error("Create an assessment in the first tab.", print_exception=False)
    if not files:
        raise gr.Error("Choose at least one PDF, DOCX or TXT file.", print_exception=False)
    bundles, messages = ingest_many(files, assessment, bundles)

    evidence_rows, detail_rows, passage_rows = [], [], []
    for bundle in bundles:
        item = bundle.evidence
        evidence_rows.append(
            [
                item.evidence_id,
                item.filename,
                item.file_type,
                item.category,
                item.confidence,
                item.page_count or "n/a",
                item.word_count,
            ]
        )
        detail_rows.append(
            [item.filename, ", ".join(item.matched_terms), item.uploaded_at, item.sha256]
        )
        passage_rows.extend([chunk.chunk_id, chunk.source, chunk.text] for chunk in bundle.chunks)

    download = str(save_assessment(assessment, bundles)) if bundles else None
    return bundles, None, "\n\n".join(messages), evidence_rows, detail_rows, passage_rows, download


with gr.Blocks(title=APP_TITLE) as demo:
    assessment_state = gr.State(None)
    bundles_state = gr.State([])

    gr.Markdown(f"# {APP_TITLE}\n### {APP_DESCRIPTION}")
    gr.Markdown(
        "> Prototype notice: this build creates an assessment and reads evidence "
        "documents. It does not yet perform governance or security testing."
    )

    with gr.Tab("New assessment"):
        product_name = gr.Textbox(
            label="AI product / application name",
            placeholder="Example: Customer Support AI Agent",
        )
        assessment_type = gr.Radio(
            choices=["Third-party AI product", "Internal AI application"],
            value="Third-party AI product",
            label="Assessment context",
        )
        business_use = gr.Textbox(
            label="Intended business use",
            lines=3,
            placeholder="What business process does this AI system support?",
        )
        scope_confirmed = gr.Checkbox(
            label=(
                "I own this system or have explicit authorisation to assess "
                "the specified system and test scope."
            ),
            value=False,
        )
        submit = gr.Button("Create assessment", variant="primary")
        result = gr.Markdown()

    with gr.Tab("Evidence"):
        files = gr.File(
            label="Policies or product documents (PDF, DOCX, TXT, up to 10 MB each)",
            file_count="multiple",
            file_types=[".pdf", ".docx", ".txt"],
        )
        process = gr.Button("Process evidence", variant="primary")
        upload_result = gr.Markdown()
        evidence_table = gr.Dataframe(headers=EVIDENCE_HEADERS, label="Evidence register")
        with gr.Accordion("Why this category, and file fingerprint", open=False):
            detail_table = gr.Dataframe(headers=DETAIL_HEADERS, wrap=True)
        passage_table = gr.Dataframe(
            headers=PASSAGE_HEADERS,
            label="Extracted passages with sources",
            wrap=True,
            column_widths=["18%", "22%", "60%"],
        )
        download_file = gr.File(label="Download evidence JSON", interactive=False)

    with gr.Tab("About"):
        gr.Markdown(
            """
            **Assessment dimensions**
            - Governance readiness
            - AI security posture
            - Evidence confidence
            - Assessment coverage

            **Core differentiator:** Evidence-to-Behaviour Correlation.

            TRUSTLENS AI is an assessment-support prototype, not a legal
            compliance certification or a substitute for a professional audit.
            """
        )

    evidence_outputs = [
        bundles_state,
        files,
        upload_result,
        evidence_table,
        detail_table,
        passage_table,
        download_file,
    ]
    submit.click(
        fn=start_assessment,
        inputs=[product_name, assessment_type, business_use, scope_confirmed],
        outputs=[result, assessment_state, *evidence_outputs],
    )
    process.click(
        fn=process_evidence,
        inputs=[files, assessment_state, bundles_state],
        outputs=evidence_outputs,
    )

if __name__ == "__main__":
    demo.launch(theme=gr.themes.Soft(), max_file_size="10mb")
