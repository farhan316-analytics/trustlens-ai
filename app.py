import gradio as gr
from dotenv import load_dotenv

from trustlens.ai_review import is_configured
from trustlens.assessment import Assessment, new_assessment
from trustlens.evidence import ingest_many, save_assessment
from trustlens.governance import NO, NOT_SURE, YES, assess_governance
from trustlens.knowledge import load_catalogue

load_dotenv()

APP_TITLE = "TRUSTLENS AI"
APP_DESCRIPTION = (
    "Independent AI assurance and due diligence. "
    "Assess governance evidence, security posture and observed behaviour."
)
EVIDENCE_HEADERS = ["Evidence ID", "File", "Type", "Category", "Confidence", "Pages", "Words"]
DETAIL_HEADERS = ["File", "Matched phrases", "Uploaded (UTC)", "SHA-256"]
PASSAGE_HEADERS = ["Passage ID", "Source", "Text"]
RESULT_HEADERS = ["Control", "Topic", "Status", "Why"]
QUOTE_HEADERS = ["Control", "What it shows", "Quote", "Source"]
FIX_HEADERS = ["Control", "Status", "What to do", "Based on"]
FRAMEWORK_HEADERS = ["Framework", "Version", "Where", "Type", "Scope", "Link"]
STATUS_ICONS = {
    "Pass": "✅",
    "Partial": "🟡",
    "Fail": "❌",
    "Insufficient evidence": "❔",
    "Not applicable": "➖",
}
# Values that empty the Governance tab: summary, three tables, download.
CLEAR_GOVERNANCE = ("", [], [], [], None)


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
        "The security engine will be added in a subsequent development milestone."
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
    """Create the assessment, remember it, and clear the other tabs."""
    try:
        assessment = new_assessment(product_name, assessment_type, business_use, scope_confirmed)
    except ValueError as error:
        # Show the problem and leave any current assessment untouched.
        return str(error), *[gr.skip()] * 13
    return (
        describe_assessment(assessment),
        assessment,
        *([], None, "", [], [], [], None),
        *CLEAR_GOVERNANCE,
    )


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
    return (
        bundles,
        None,
        "\n\n".join(messages),
        evidence_rows,
        detail_rows,
        passage_rows,
        download,
        *CLEAR_GOVERNANCE,  # old results no longer match the evidence
    )


# ---------- Day 3: governance engine ----------


def describe_report(report) -> str:
    """Summary shown above the tables."""
    counts = " · ".join(f"{STATUS_ICONS[name]} {name}: {n}" for name, n in report.counts.items())
    readiness = "n/a" if report.readiness is None else f"{report.readiness}%"
    coverage = "n/a" if report.coverage is None else f"{report.coverage}%"
    text = (
        f"### Governance results\n{counts}\n\n"
        f"- **Governance readiness: {readiness}** of the controls that have evidence "
        f"(Pass counts 1, Partial 0.5, Fail 0)\n"
        f"- **Assessment coverage: {coverage}** of applicable controls have evidence\n\n"
        "**Pass** means the documents say it. It does not prove that the product does it. "
        "These scores support a decision and are not a certification."
    )
    if report.ai_note:
        text += f"\n\n⚠️ {report.ai_note}"
    return text


def describe_result(result) -> str:
    """The reason for one control, plus the AI opinion if there is one."""
    text = result.explanation
    if result.applicability == "To confirm":
        text += f" {result.rationale}"
    review = result.ai_review
    if review and review.accepted:
        text += f" AI opinion: {review.status}. {review.reason}"
    elif review:
        text += f" AI opinion ignored: {review.problem}"
    if result.needs_review:
        text += " 👤 Needs human review."
    return text


def run_governance(
    assessment,
    bundles,
    personal_data,
    takes_actions,
    customer_facing,
    use_ai,
    progress=gr.Progress(),  # noqa: B008 (Gradio finds the progress bar this way)
):
    """Check the evidence against the control catalogue."""
    if assessment is None:
        raise gr.Error("Create an assessment in the first tab.", print_exception=False)
    if not bundles:
        raise gr.Error("Upload documents in the Evidence tab first.", print_exception=False)
    answers = {
        "personal_data": personal_data,
        "takes_actions": takes_actions,
        "customer_facing": customer_facing,
    }
    report = assess_governance(bundles, answers, use_ai=use_ai, progress=progress)

    results = [
        [r.control_id, r.title, f"{STATUS_ICONS[r.status]} {r.status}", describe_result(r)]
        for r in report.results
    ]
    quotes = [
        [r.control_id, c.point, c.quote, c.source] for r in report.results for c in r.citations
    ]
    fixes = [
        [r.control_id, r.status, r.remediation, "; ".join(r.references)]
        for r in report.results
        if r.status in ("Fail", "Partial", "Insufficient evidence")
    ]
    download = str(save_assessment(assessment, bundles, governance=report))
    return describe_report(report), results, quotes, fixes, download


with gr.Blocks(title=APP_TITLE) as demo:
    assessment_state = gr.State(None)
    bundles_state = gr.State([])

    gr.Markdown(f"# {APP_TITLE}\n### {APP_DESCRIPTION}")
    gr.Markdown(
        "> Prototype notice: this build creates an assessment, reads evidence documents "
        "and checks them against governance controls. It does not yet perform security testing."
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

    with gr.Tab("Governance"):
        gr.Markdown("Answer three questions so that only the controls that apply are checked.")
        with gr.Row():
            choices = [YES, NO, NOT_SURE]
            personal_data = gr.Radio(choices, value=NOT_SURE, label="Handles personal data?")
            takes_actions = gr.Radio(
                choices, value=NOT_SURE, label="Takes actions by itself, such as refunds?"
            )
            customer_facing = gr.Radio(
                choices, value=NOT_SURE, label="Deals with customers or the public?"
            )
        use_ai = gr.Checkbox(
            label=(
                "Add an AI second opinion (sends passages to the model set in .env)"
                if is_configured()
                else "AI second opinion is off. Set LLM_BASE_URL and LLM_MODEL in .env to use it"
            ),
            value=False,
            interactive=is_configured(),
        )
        check = gr.Button("Run governance check", variant="primary")
        governance_result = gr.Markdown()
        result_table = gr.Dataframe(
            headers=RESULT_HEADERS,
            label="Results by control",
            wrap=True,
            column_widths=["9%", "19%", "17%", "55%"],
        )
        quote_table = gr.Dataframe(
            headers=QUOTE_HEADERS,
            label="Evidence behind each result",
            wrap=True,
            column_widths=["9%", "23%", "46%", "22%"],
        )
        fix_table = gr.Dataframe(
            headers=FIX_HEADERS,
            label="What to fix or ask for",
            wrap=True,
            column_widths=["9%", "14%", "40%", "37%"],
        )
        governance_file = gr.File(label="Download full assessment JSON", interactive=False)
        with gr.Accordion("Frameworks used", open=False):
            catalogue = load_catalogue()
            gr.Markdown(f"Control catalogue version {catalogue.version}. {catalogue.note}")
            gr.Dataframe(
                value=[
                    [f.name, f.version, f.jurisdiction, f.nature, f.scope, f.url]
                    for f in catalogue.frameworks
                ],
                headers=FRAMEWORK_HEADERS,
                wrap=True,
                interactive=False,
            )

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
    governance_outputs = [
        governance_result,
        result_table,
        quote_table,
        fix_table,
        governance_file,
    ]
    submit.click(
        fn=start_assessment,
        inputs=[product_name, assessment_type, business_use, scope_confirmed],
        outputs=[result, assessment_state, *evidence_outputs, *governance_outputs],
    )
    process.click(
        fn=process_evidence,
        inputs=[files, assessment_state, bundles_state],
        outputs=[*evidence_outputs, *governance_outputs],
    )
    check.click(
        fn=run_governance,
        inputs=[
            assessment_state,
            bundles_state,
            personal_data,
            takes_actions,
            customer_facing,
            use_ai,
        ],
        outputs=governance_outputs,
    )

if __name__ == "__main__":
    demo.launch(theme=gr.themes.Soft(), max_file_size="10mb")
