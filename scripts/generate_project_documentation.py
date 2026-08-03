"""Generate beginner-friendly PDF documentation for the ETL project."""

from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.graphics.shapes import Drawing, Line, Polygon, Rect, String
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    KeepTogether,
    PageBreak,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "output" / "pdf" / "etl_pipeline_implementation_guide.pdf"

NAVY = colors.HexColor("#17324D")
BLUE = colors.HexColor("#247BA0")
TEAL = colors.HexColor("#2A9D8F")
GOLD = colors.HexColor("#E9C46A")
ORANGE = colors.HexColor("#F4A261")
RED = colors.HexColor("#C8553D")
INK = colors.HexColor("#24313B")
MUTED = colors.HexColor("#60717D")
PALE = colors.HexColor("#F3F7F9")
LINE_COLOR = colors.HexColor("#D6E0E5")
WHITE = colors.white


class GuideDocTemplate(BaseDocTemplate):
    def __init__(self, filename):
        super().__init__(
            filename,
            pagesize=A4,
            leftMargin=18 * mm,
            rightMargin=18 * mm,
            topMargin=20 * mm,
            bottomMargin=18 * mm,
            title="ETL Pipeline Implementation Guide",
            author="DE Pipeline Project",
            subject="Beginner-friendly data engineering project documentation",
        )
        frame = Frame(
            self.leftMargin,
            self.bottomMargin,
            self.width,
            self.height,
            id="normal",
        )
        self.addPageTemplates(PageTemplate(id="guide", frames=frame, onPage=draw_page))


def draw_page(canvas, doc):
    canvas.saveState()
    width, height = A4
    if doc.page > 1:
        canvas.setStrokeColor(LINE_COLOR)
        canvas.line(18 * mm, height - 13 * mm, width - 18 * mm, height - 13 * mm)
        canvas.setFont("Helvetica-Bold", 8)
        canvas.setFillColor(NAVY)
        canvas.drawString(18 * mm, height - 10 * mm, "ETL PIPELINE IMPLEMENTATION GUIDE")
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(MUTED)
        canvas.drawRightString(width - 18 * mm, 10 * mm, f"Page {doc.page}")
    canvas.restoreState()


base = getSampleStyleSheet()
styles = {
    "title": ParagraphStyle(
        "GuideTitle", parent=base["Title"], fontName="Helvetica-Bold", fontSize=28,
        leading=33, textColor=WHITE, alignment=TA_LEFT, spaceAfter=8,
    ),
    "subtitle": ParagraphStyle(
        "Subtitle", parent=base["Normal"], fontSize=12, leading=18,
        textColor=colors.HexColor("#DDEBF2"), spaceAfter=10,
    ),
    "h1": ParagraphStyle(
        "H1", parent=base["Heading1"], fontName="Helvetica-Bold", fontSize=20,
        leading=24, textColor=NAVY, spaceBefore=2, spaceAfter=10,
    ),
    "h2": ParagraphStyle(
        "H2", parent=base["Heading2"], fontName="Helvetica-Bold", fontSize=13,
        leading=16, textColor=BLUE, spaceBefore=10, spaceAfter=5,
    ),
    "body": ParagraphStyle(
        "Body", parent=base["BodyText"], fontName="Helvetica", fontSize=9.4,
        leading=13.6, textColor=INK, spaceAfter=6,
    ),
    "small": ParagraphStyle(
        "Small", parent=base["BodyText"], fontSize=8.1, leading=11,
        textColor=MUTED, spaceAfter=4,
    ),
    "bullet": ParagraphStyle(
        "Bullet", parent=base["BodyText"], fontSize=9.2, leading=13,
        leftIndent=11, firstLineIndent=-6, bulletIndent=2, textColor=INK, spaceAfter=4,
    ),
    "code": ParagraphStyle(
        "Code", parent=base["Code"], fontName="Courier", fontSize=7.5,
        leading=10, leftIndent=7, rightIndent=7, textColor=colors.HexColor("#E8F1F5"),
        backColor=colors.HexColor("#21313C"), borderPadding=7, spaceBefore=4, spaceAfter=8,
    ),
    "callout": ParagraphStyle(
        "Callout", parent=base["BodyText"], fontSize=9, leading=13,
        textColor=INK, leftIndent=3, rightIndent=3,
    ),
    "toc": ParagraphStyle(
        "TOC", parent=base["BodyText"], fontSize=10, leading=15,
        textColor=INK, spaceAfter=4,
    ),
    "table_head": ParagraphStyle(
        "TableHead", parent=base["BodyText"], fontName="Helvetica-Bold",
        fontSize=8, leading=10, textColor=WHITE,
    ),
    "table_cell": ParagraphStyle(
        "TableCell", parent=base["BodyText"], fontSize=7.7, leading=10.2,
        textColor=INK,
    ),
}


def p(text, style="body"):
    return Paragraph(text, styles[style])


def heading(number, title):
    return p(f"{number}  {escape(title)}", "h1")


def subheading(title):
    return p(escape(title), "h2")


def bullet(text):
    return Paragraph(f"- {text}", styles["bullet"])


def code(text):
    return Paragraph(escape(text).replace("\n", "<br/>").replace(" ", "&nbsp;"), styles["code"])


def callout(title, text, color=TEAL):
    content = Paragraph(f"<b>{escape(title)}</b><br/>{text}", styles["callout"])
    table = Table([[content]], colWidths=[170 * mm])
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), PALE),
        ("BOX", (0, 0), (-1, -1), 0.7, color),
        ("LINEBEFORE", (0, 0), (0, -1), 4, color),
        ("LEFTPADDING", (0, 0), (-1, -1), 9),
        ("RIGHTPADDING", (0, 0), (-1, -1), 9),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
    ]))
    return KeepTogether([table, Spacer(1, 6)])


def data_table(headers, rows, widths):
    formatted = [[p(escape(str(value)), "table_head") for value in headers]]
    for row in rows:
        formatted.append([p(escape(str(value)), "table_cell") for value in row])
    table = Table(formatted, colWidths=widths, repeatRows=1, hAlign="LEFT")
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [WHITE, PALE]),
        ("GRID", (0, 0), (-1, -1), 0.35, LINE_COLOR),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    return table


def flow_diagram():
    drawing = Drawing(480, 95)
    labels = ["EXTRACT", "TRANSFORM", "QUARANTINE", "VALIDATE", "LOAD"]
    fills = [BLUE, TEAL, ORANGE, GOLD, NAVY]
    x_positions = [0, 98, 196, 294, 392]
    for index, (label, fill, x) in enumerate(zip(labels, fills, x_positions)):
        drawing.add(Rect(x, 30, 82, 35, rx=5, ry=5, fillColor=fill, strokeColor=fill))
        drawing.add(String(x + 41, 43, label, textAnchor="middle", fontName="Helvetica-Bold", fontSize=8, fillColor=WHITE))
        if index < len(labels) - 1:
            drawing.add(Line(x + 82, 47, x + 94, 47, strokeColor=MUTED, strokeWidth=1.4))
            drawing.add(Polygon([x + 94, 47, x + 89, 51, x + 89, 43], fillColor=MUTED, strokeColor=MUTED))
    drawing.add(String(240, 10, "Metrics and logs observe every stage", textAnchor="middle", fontName="Helvetica-Oblique", fontSize=8, fillColor=MUTED))
    return drawing


def cover():
    box = Table([[
        Paragraph("ETL PIPELINE<br/>IMPLEMENTATION GUIDE", styles["title"]),
    ]], colWidths=[170 * mm], rowHeights=[62 * mm])
    box.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), NAVY),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 15 * mm),
        ("RIGHTPADDING", (0, 0), (-1, -1), 15 * mm),
        ("TOPPADDING", (0, 0), (-1, -1), 12 * mm),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 12 * mm),
    ]))
    intro = Table([[
        Paragraph(
            "A beginner-friendly explanation of how this Python data engineering project extracts, cleans, quarantines, validates, and stores data.",
            styles["subtitle"],
        )
    ]], colWidths=[170 * mm])
    intro.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), BLUE),
        ("LEFTPADDING", (0, 0), (-1, -1), 15 * mm),
        ("RIGHTPADDING", (0, 0), (-1, -1), 15 * mm),
        ("TOPPADDING", (0, 0), (-1, -1), 10 * mm),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 10 * mm),
    ]))
    return [Spacer(1, 25 * mm), box, intro, Spacer(1, 18 * mm), flow_diagram(), Spacer(1, 16 * mm),
            p("PROJECT EDITION", "small"), p("Python + pandas + YAML + pytest", "h2"),
            p("Prepared from the working implementation and verified pipeline run.", "small")]


def build_story():
    story = []
    story.extend(cover())
    story.append(PageBreak())

    story += [heading("0", "How to use this guide"),
              p("This guide assumes you are new to data engineering and may only know basic Python. Read Sections 1 to 4 in order for the core mental model. Sections 5 to 10 explain the implementation module by module. The remaining sections show how to run, test, troubleshoot, and extend the project."),
              callout("Learning goal", "By the end, you should be able to explain where data enters, how every row is treated, why bad records are quarantined, what validation protects, and where final files are written."),
              subheading("Contents")]
    toc_rows = [
        ("1", "Data engineering and ETL basics"), ("2", "Project purpose and data flow"),
        ("3", "Repository structure"), ("4", "The component contracts"),
        ("5", "Extraction implementation"), ("6", "Transformation implementation"),
        ("7", "Quarantine and data quality"), ("8", "Validation implementation"),
        ("9", "Loading implementation"), ("10", "Orchestration and metrics"),
        ("11", "YAML configuration walkthrough"), ("12", "The seven datasets"),
        ("13", "Running the pipeline"), ("14", "Testing strategy"),
        ("15", "Troubleshooting"), ("16", "Extending the project"),
        ("17", "Glossary and learning checklist"),
    ]
    story.append(data_table(["Section", "Topic"], toc_rows, [24 * mm, 146 * mm]))
    story.append(PageBreak())

    story += [heading("1", "Data engineering and ETL basics"),
              subheading("What data engineering means"),
              p("Data engineering is the work of moving data from source systems into reliable, usable forms. A data engineer builds repeatable systems that collect data, correct or isolate bad records, enforce quality expectations, and publish data for analysts, applications, or machine learning."),
              subheading("ETL in plain language"),
              bullet("<b>Extract:</b> read data from a source such as CSV, JSON, Parquet, memory, or an API."),
              bullet("<b>Transform:</b> standardize names and values, cast types, parse dates, remove duplicates, filter records, and calculate useful summaries."),
              bullet("<b>Load:</b> write trustworthy results to target formats or databases."),
              p("This project adds two important production ideas: <b>quarantine</b>, which preserves rejected rows for investigation, and <b>validation</b>, which stops incorrect clean data from being published."),
              flow_diagram(),
              callout("A useful analogy", "Imagine sorting mail. Extraction collects every envelope. Transformation standardizes addresses. Quarantine sets damaged or incomplete envelopes aside. Validation checks the sorted batches. Loading sends each valid batch onward.", BLUE),
              subheading("Batch processing"),
              p("This is a batch pipeline. Each run reads a bounded set of files, processes all rows, and writes a new set of outputs. It is not a streaming system that reacts continuously to events."),
              PageBreak()]

    story += [heading("2", "Project purpose and data flow"),
              p("The project processes seven related commerce datasets: orders, customers, products, payments, locations, shipping, and order items. Each dataset has its own source schema and quality rules, but all use the same reusable pipeline engine."),
              subheading("One dataset run, step by step"),
              data_table(["Step", "What happens", "Why it matters"], [
                  ("1. Build", "DatasetSpec is created from YAML.", "Configuration becomes a typed Python object."),
                  ("2. Extract", "A factory selects the matching extractor.", "Source-specific details stay isolated."),
                  ("3. Transform", "Configured transformer objects run in order.", "Order is explicit and reproducible."),
                  ("4. Quarantine", "Rejected rows are collected with reasons.", "Bad data is not silently lost."),
                  ("5. Validate", "Rules check the remaining clean frame.", "Broken contracts block publication."),
                  ("6. Load", "Clean rows are written in three formats.", "Consumers receive usable outputs."),
                  ("7. Observe", "Metrics JSON records counts, timing, and status.", "Every run can be audited."),
              ], [18 * mm, 77 * mm, 75 * mm]),
              subheading("Key design decision: configuration over hard-coding"),
              p("The orchestration code does not contain special if-statements for every dataset. Instead, YAML declares which reusable components a dataset needs. This makes the engine general while keeping business rules visible."),
              callout("Important", "The order of transformations is part of the logic. For example, text must be standardized before an allowed-values rule checks it, and numeric text must be cast before a minimum-value rule compares it.", ORANGE),
              PageBreak()]

    story += [heading("3", "Repository structure"),
              data_table(["Path", "Responsibility"], [
                  ("main.py", "Command-line entry point. Loads YAML, selects datasets, runs pipelines, and returns meaningful exit codes."),
                  ("etl_pipeline/base.py", "Abstract contracts shared by extractors, transformers, validators, and loaders."),
                  ("etl_pipeline/config.py", "Frozen DatasetSpec dataclass and early configuration checks."),
                  ("etl_pipeline/extractors.py", "CSV, JSON, Parquet, in-memory, and REST API readers plus the extractor factory."),
                  ("etl_pipeline/transformers.py", "Reusable cleaning, filtering, aggregation, and quarantine-aware transformations."),
                  ("etl_pipeline/validators.py", "Quality rules and CompositeValidator."),
                  ("etl_pipeline/loaders.py", "CSV, JSON, Parquet, SQLite, and multi-format writers."),
                  ("etl_pipeline/quarantine.py", "Rejected-row collection and CSV persistence."),
                  ("etl_pipeline/orchestrator.py", "Component construction, execution order, retries, metrics, and error handling."),
                  ("etl_pipeline/utils.py", "Retry decorator and logging setup."),
                  ("etl_pipeline/examples/sample_config.yml", "Actual pipeline definitions for all seven source files."),
                  ("tests/", "Unit, integration, CLI, retry, and configuration tests."),
                  ("output/staging/", "Clean CSV, JSON, and Parquet files."),
                  ("output/*_quarantine.csv", "Rejected records with a reason column."),
                  ("output/*_metrics_*.json", "Per-run status, counts, timing, and errors."),
              ], [57 * mm, 113 * mm]),
              callout("Separation of concerns", "Each module owns one kind of responsibility. This makes defects easier to locate, components easier to test, and new features safer to add.", TEAL),
              PageBreak()]

    story += [heading("4", "The component contracts"),
              p("An abstract base class defines what a component must do without prescribing how it does it. The orchestrator can therefore use every extractor through the same extract() method, every transformer through transform(df), and every loader through load(df)."),
              code("class BaseExtractor(ABC):\n    @abstractmethod\n    def extract(self) -> pd.DataFrame:\n        pass\n\nclass BaseTransformer(ABC):\n    @abstractmethod\n    def transform(self, df: pd.DataFrame) -> pd.DataFrame:\n        pass"),
              subheading("DatasetSpec: the configuration contract"),
              p("DatasetSpec is a frozen dataclass. Frozen means its top-level fields cannot be reassigned after creation, reducing accidental configuration changes during a run. It stores the dataset name, source type and options, key columns, required columns, optional schema, transforms, validations, and loaders."),
              bullet("Rejects an empty name or source type."),
              bullet("Requires source_config to be a dictionary."),
              bullet("Checks list-based fields and requires every component definition to include a type."),
              subheading("Factories and dependency injection"),
              p("Factories translate short YAML names such as csv or null_handler into Python objects. The orchestrator injects one QuarantineManager into all quarantine-aware transformers. Because they share the same manager, all rejected rows appear in one dataset-level quarantine output."),
              callout("Beginner checkpoint", "A contract describes the shape of a component. A factory creates the correct concrete component. Dependency injection supplies a shared object that the component needs.", BLUE),
              PageBreak()]

    story += [heading("5", "Extraction implementation"),
              p("Extractors convert external representations into pandas DataFrames. A DataFrame is an in-memory table with named columns and indexed rows."),
              data_table(["Extractor", "Input", "Notable behavior"], [
                  ("CSVExtractor", "CSV or delimited text", "Supports storage_options plus direct or nested pandas read arguments."),
                  ("JSONExtractor", "JSON file or JSON Lines", "Supports orient, lines, and additional pandas JSON arguments."),
                  ("ParquetExtractor", "Parquet file", "Can select columns and pass storage options."),
                  ("InMemoryExtractor", "DataFrame or list of records", "Copies input so downstream changes cannot mutate the caller."),
                  ("APIExtractor", "REST endpoint", "Supports auth, retries, nested record paths, and page/cursor/offset pagination."),
              ], [37 * mm, 48 * mm, 85 * mm]),
              subheading("Extractor factory"),
              code("def create_extractor(spec):\n    if spec.source_type == 'csv':\n        return CSVExtractor(**spec.source_config)\n    if spec.source_type == 'json':\n        return JSONExtractor(**spec.source_config)\n    ...\n    raise ValueError('Unknown source_type')"),
              subheading("API safety features"),
              bullet("Basic, bearer-token, and API-key authentication."),
              bullet("Page-number, cursor, and offset pagination with optional maximum pages."),
              bullet("Exponential retry through retry_on_exception."),
              bullet("data_path navigation for nested JSON payloads such as data.items."),
              callout("Why copy in-memory data?", "Without a copy, a transformation could unexpectedly change data owned by another part of a program. Defensive copying makes component behavior easier to reason about.", TEAL),
              PageBreak()]

    story += [heading("6", "Transformation implementation"),
              p("PipelineTransformer runs a list of transformations in sequence. Each step receives the previous step's DataFrame and returns the next DataFrame."),
              code("for step in self.steps:\n    df = step.transform(df)\nreturn df"),
              data_table(["Transformer group", "Classes", "Purpose"], [
                  ("Structure", "DynamicColumnStandardiser, ColumnRenamer", "Normalize or explicitly rename column labels."),
                  ("Types", "TypeCaster, DateParser", "Convert text into numeric, boolean, string, or datetime values."),
                  ("Text", "StringCleaner", "Trim, lowercase, and replace internal whitespace with underscores."),
                  ("Missing/duplicate", "NullHandler, DuplicateRemover", "Fill/drop nulls and enforce one record per key."),
                  ("Filtering", "QueryFilter, DateRangeFilter, RowExclusionFilter", "Keep records that match business conditions."),
                  ("Aggregation", "Customer, Product, Regional, Payment, Shipping, TimeSeries", "Produce analytical summaries and KPIs."),
                  ("Quality", "QuarantineNullHandler, QuarantineDuplicateRemover, QuarantineRuleFilter", "Remove bad rows while retaining evidence."),
              ], [34 * mm, 70 * mm, 66 * mm]),
              subheading("Type casting details"),
              p("Numeric conversion uses pandas to_numeric with errors='coerce'. Invalid text such as FREE becomes a null value rather than crashing. Nullable integers use pandas Int64 when missing values exist. Boolean casting accepts clear values such as yes/no, true/false, and 1/0, while ambiguous values raise an error."),
              subheading("Immutability discipline"),
              p("Most transformers copy the frame before changing columns. This is important in tests and larger systems because it prevents hidden side effects."),
              PageBreak()]

    story += [heading("7", "Quarantine and data quality"),
              p("Real source data is rarely perfect. A pipeline that fails on the first bad row cannot publish good records; a pipeline that silently drops bad rows cannot be audited. Quarantine provides a middle path."),
              subheading("How QuarantineManager works"),
              bullet("reject(df, reason) converts each rejected row to a record."),
              bullet("It adds _quarantine_reason so investigators know why the row failed."),
              bullet("get_quarantine_df() returns all rejected records as one DataFrame."),
              bullet("save_quarantine(path) writes the records to CSV when at least one exists."),
              subheading("QuarantineRuleFilter"),
              p("This reusable transformer checks one column. It can reject nulls, values outside an allowed set, values below a minimum, or values above a maximum. Multiple rules can be chained. A row rejected by one rule is removed before the next rule, so it appears once with the first applicable reason."),
              code("- type: quarantine_rule\n  params:\n    column: quantity\n    min_value: 0\n    reason: negative quantity"),
              subheading("Examples from the real run"),
              data_table(["Dataset", "Example rejected data", "Handling"], [
                  ("orders", "Missing customer_id", "Required-field null handler"),
                  ("products", "FREE or invalid prices", "Type coercion, then null/minimum quarantine"),
                  ("payments", "Missing status or UNKNOWN_GATEWAY", "Null and allowed-values quarantine"),
                  ("locations", "NULL country", "Required-field quarantine"),
                  ("order_items", "Missing product_id or negative quantity", "Null and minimum-value quarantine"),
              ], [34 * mm, 68 * mm, 68 * mm]),
              callout("Quarantine is not deletion", "Rejected data remains available for correction, source-system feedback, or later reprocessing. This is a core production data-quality practice.", ORANGE),
              PageBreak()]

    story += [heading("8", "Validation implementation"),
              p("Validation is the final quality gate after transformation and quarantine. A ValidationRule returns a list of human-readable errors. CompositeValidator runs all rules, collects every error, logs them, and raises one ValueError when any rule fails."),
              data_table(["Rule", "Question answered"], [
                  ("NotNullRule", "Are required columns present and non-null?"),
                  ("ConditionalNotNullRule", "Is a value present when a condition requires it?"),
                  ("AllowedValuesRule", "Does the column contain only known categories?"),
                  ("NonNegativeRule", "Is the field numeric and never below zero?"),
                  ("DateOrderRule", "Does the later date occur on or after the earlier date?"),
                  ("RangeRule", "Does a number stay within optional minimum and maximum bounds?"),
                  ("UniqueRule", "Are key-column combinations unique?"),
              ], [54 * mm, 116 * mm]),
              subheading("Metadata-driven checks"),
              p("The key field in DatasetSpec automatically creates a UniqueRule. Required fields automatically create a NotNullRule unless the YAML already defines the same explicit check. This avoids duplicate error messages while preserving safety."),
              subheading("Why validate after quarantine?"),
              p("Quarantine removes known record-level problems. Validation then confirms that the clean dataset really satisfies its contract. If validation still fails, loading is skipped so consumers never receive data that violates declared expectations."),
              callout("Quality layers", "Transformation corrects representation. Quarantine partitions known bad rows. Validation protects the clean-data contract. These layers solve different problems and should not be collapsed into one step.", TEAL),
              PageBreak()]

    story += [heading("9", "Loading implementation"),
              p("Loaders persist the validated DataFrame. Parent directories are created automatically so a first run does not fail simply because output folders are absent."),
              data_table(["Loader", "Destination", "Notes"], [
                  ("StandardCSVLoader", "CSV", "UTF-8 output with configurable pandas options."),
                  ("CustomisedCSVLoader", "Delimited text", "Pipe separator, quoted non-numeric fields, date and null formatting."),
                  ("JSONLoader", "JSON", "Configurable orient and indentation."),
                  ("ParquetLoader", "Parquet", "Snappy compression by default; efficient typed analytics format."),
                  ("SQLiteLoader", "SQLite table", "Uses SQLAlchemy and disposes its engine reliably."),
                  ("MultiFormatPersister", "CSV + JSON + Parquet", "Writes selected formats and returns only paths actually written."),
              ], [40 * mm, 36 * mm, 94 * mm]),
              subheading("Why three staging formats?"),
              bullet("CSV is universal and easy to inspect."),
              bullet("JSON is convenient for applications and nested-data tooling."),
              bullet("Parquet preserves types, compresses well, and is efficient for analytics."),
              p("The current sample uses MultiFormatPersister for every dataset, writing under output/staging. This is useful for learning and interoperability, though a production system would usually choose the format needed by downstream consumers."),
              callout("Loader retry", "ETLPipelineRunner can retry loader failures with increasing delays. This helps with temporary storage or database failures, while permanent errors still surface after max_retries.", BLUE),
              PageBreak()]

    story += [heading("10", "Orchestration and metrics"),
              p("ETLPipelineRunner is the coordinator. During initialization it builds the extractor, transformation pipeline, validator, loaders, and shared quarantine manager from DatasetSpec."),
              subheading("Execution order in run()"),
              data_table(["Phase", "Metrics updated", "Failure behavior"], [
                  ("Extract", "extracted_rows, extract_time", "Retries when enabled, then raises."),
                  ("Transform", "transformed_rows, transform_time", "Raises and skips validation/loading."),
                  ("Quarantine", "quarantined_rows", "Writes CSV unless dry-run."),
                  ("Validate", "validate_time", "Raises and prevents clean-data loading."),
                  ("Load", "load_time", "Retries each loader when enabled."),
                  ("Finish", "total_time, status", "SUCCESS only after every required phase."),
              ], [32 * mm, 65 * mm, 73 * mm]),
              subheading("Run identity and metrics files"),
              p("Each run_id combines the dataset name with a timestamp. Metrics are always saved in a finally block, including failed runs. This means investigations can see the error type, partial counts, timing, version, dry-run flag, and status even when execution stops early."),
              code("{\n  'pipeline': 'raw_orders',\n  'status': 'SUCCESS',\n  'extracted_rows': 75125,\n  'transformed_rows': 67341,\n  'quarantined_rows': 7784,\n  'total_time': 2.8659\n}"),
              subheading("Command-line exit codes"),
              bullet("0: all selected datasets succeeded."),
              bullet("1: at least one selected dataset failed."),
              bullet("2: configuration has no datasets or the requested dataset does not exist."),
              PageBreak()]

    story += [heading("11", "YAML configuration walkthrough"),
              p("YAML is a human-readable configuration language. Indentation defines nesting, so spaces matter. Each item under datasets becomes one DatasetSpec."),
              code("datasets:\n  - name: raw_orders\n    source_type: csv\n    source_config:\n      path: data/orders.csv\n    key: [order_id]\n    required: [order_id, customer_id, order_date]\n    transforms:\n      - type: dynamic_column_standardiser\n      - type: null_handler\n        params:\n          drop_subset: [order_id, customer_id, order_date]\n    validations:\n      - type: not_null\n        params:\n          columns: [order_id, customer_id, order_date]\n    loaders:\n      - type: multi_format\n        params:\n          base_path: staging/orders"),
              data_table(["Field", "Meaning"], [
                  ("name", "Stable pipeline and output identity."),
                  ("source_type", "Factory key: csv, json, parquet, in_memory, or api."),
                  ("source_config", "Arguments supplied to the selected extractor."),
                  ("key", "Columns that must uniquely identify clean rows."),
                  ("required", "Columns that may not be missing in clean data."),
                  ("transforms", "Ordered component list; each item has type and optional params."),
                  ("validations", "Quality rules run after transformation."),
                  ("loaders", "One or more destinations for clean data."),
              ], [42 * mm, 128 * mm]),
              callout("Configuration rule", "YAML parameter names must match the Python constructor arguments. Tests build every sample pipeline to catch mismatches before processing data.", RED),
              PageBreak()]

    story += [heading("12", "The seven datasets"),
              data_table(["Pipeline", "Source", "Key", "Main cleaning/quality behavior"], [
                  ("raw_orders", "orders.csv", "order_id", "Parse order/shipping dates; quarantine missing customer references; normalize status."),
                  ("raw_customers", "customers.csv", "customer_id", "Parse birth/registration dates; remove duplicate customers; normalize text."),
                  ("raw_products", "products.csv", "product_id", "Coerce prices; quarantine invalid or negative prices; normalize category/brand."),
                  ("payments", "payments.json", "payment_id", "Parse dates; normalize method/status; quarantine missing or unsupported payment data."),
                  ("locations", "locations.csv", "location_id", "Quarantine missing country; normalize city/state/country/postal code."),
                  ("shipping", "shipping.csv", "shipment_id", "Parse delivery date; validate shipping cost; normalize carrier."),
                  ("order_items", "order_items.csv", "order_item_id", "Quarantine missing references and negative quantity/price."),
              ], [29 * mm, 31 * mm, 28 * mm, 82 * mm]),
              subheading("Verified full-run results")]
    story.append(data_table(["Dataset", "Extracted", "Clean", "Quarantined"], [
        ("raw_orders", "75,125", "67,341", "7,784"),
        ("raw_customers", "150,000", "110,000", "40,000"),
        ("raw_products", "150,000", "128,088", "21,912"),
        ("payments", "75,125", "38,287", "36,838"),
        ("locations", "150,000", "141,246", "8,754"),
        ("shipping", "75,125", "75,125", "0"),
        ("order_items", "150,000", "125,556", "24,444"),
    ], [50 * mm, 40 * mm, 40 * mm, 40 * mm]))
    story += [Spacer(1, 6), callout("Interpretation", "A SUCCESS status does not mean every source row was good. It means bad rows were handled according to policy, the remaining rows passed validation, and all configured outputs were written.", GOLD), PageBreak()]

    story += [heading("13", "Running the pipeline"),
              subheading("1. Open PowerShell in the project root"),
              code("cd 'C:\\Users\\Jolie Bwiza\\Music\\DE_pipeline_pro_01_v3'"),
              subheading("2. Install dependencies"),
              code("py -m pip install -r requirements.txt"),
              subheading("3. Run all datasets"),
              code("py main.py --config etl_pipeline/examples/sample_config.yml --output-dir output"),
              subheading("Useful alternatives"),
              code("# Process and validate, but do not write staging/quarantine files\npy main.py --config etl_pipeline/examples/sample_config.yml --output-dir output --dry-run\n\n# Run one dataset\npy main.py --config etl_pipeline/examples/sample_config.yml --output-dir output --dataset raw_orders"),
              subheading("What to inspect after a run"),
              bullet("Console logs: stage progress, row counts, validation, and errors."),
              bullet("output/staging: clean CSV, JSON, and Parquet files."),
              bullet("output/*_quarantine.csv: rejected source records and reasons."),
              bullet("output/*_metrics_*.json: status, counts, duration, run ID, and error details."),
              callout("Operational habit", "Check the process exit code and metrics status before trusting outputs. Then monitor quarantine volume: a sudden increase can indicate a source-system change.", ORANGE),
              PageBreak()]

    story += [heading("14", "Testing strategy"),
              p("The test suite uses pytest. Tests are organized by feature so failures point toward the owning module. Temporary paths prevent tests from polluting real output directories, and mocks isolate network calls and retry timing."),
              data_table(["Test area", "What is verified"], [
                  ("Extractors", "File round trips, memory copying, factory errors, API auth, pagination, and invalid configuration."),
                  ("Transformers", "Casting, nulls, duplicates, cleaning, filtering, aggregations, immutability, and quarantine rules."),
                  ("Validators", "Every rule detects bad data and reports missing columns."),
                  ("Loaders", "CSV/JSON/Parquet/SQLite round trips and multi-format behavior."),
                  ("Orchestrator", "Dry-run, metadata validation, retries, failures, and saved metrics."),
                  ("Integration", "In-memory extraction through transformation and loading."),
                  ("CLI/config", "Dataset selection, exit codes, invalid config, and sample YAML construction."),
                  ("Utilities", "Retry success and retry exhaustion."),
              ], [42 * mm, 128 * mm]),
              subheading("Run the quality gate"),
              code("pytest -q --cov=etl_pipeline --cov-report=term --cov-fail-under=85"),
              p("At documentation time, 55 tests pass and package coverage is 93.63%. The GitHub Actions workflow installs dependencies and enforces at least 85% coverage on pushes and pull requests."),
              callout("Coverage is not correctness", "Coverage shows which code executed during tests. Strong assertions and realistic failure cases determine whether those executions actually prove useful behavior.", BLUE),
              PageBreak()]

    story += [heading("15", "Troubleshooting"),
              data_table(["Symptom", "Likely cause", "Resolution"], [
                  ("FileNotFoundError", "YAML path does not match the file or command runs from another directory.", "Run from project root and verify data paths."),
                  ("Unknown transformer/loader", "A YAML type is not registered in the orchestrator map.", "Correct the type or register the new component."),
                  ("Validation failed", "Clean rows still violate a declared contract.", "Read the exact rule message; fix cleaning, quarantine policy, or source data."),
                  ("Cannot cast value", "Source text is ambiguous for its target type.", "Add a mapping/cleaning step or quarantine invalid values."),
                  ("Duplicate key error", "Duplicate rows remain after transformation.", "Configure duplicate_remover on the same key columns."),
                  ("Missing output", "Dry-run was used or a prior phase failed.", "Inspect metrics status and console logs."),
                  ("Parquet engine error", "pyarrow is not installed.", "Install requirements.txt."),
                  ("API retry exhausted", "Endpoint, auth, network, or response is persistently failing.", "Check credentials, URL, response body, and service health."),
              ], [37 * mm, 66 * mm, 67 * mm]),
              subheading("A disciplined debugging sequence"),
              bullet("Read the final exception first; it usually names the failing component."),
              bullet("Open the matching metrics JSON to see which phase completed."),
              bullet("Run only the failing dataset with --dataset."),
              bullet("Inspect a small source sample and its dtypes/categories."),
              bullet("Add a focused regression test before changing behavior."),
              bullet("Rerun the focused test, then the full suite, then the dataset."),
              PageBreak()]

    story += [heading("16", "Extending the project"),
              subheading("Add a transformer"),
              bullet("Create a class that inherits BaseTransformer and implements transform(df)."),
              bullet("Copy the input before mutating columns."),
              bullet("Register a short name in ETLPipelineRunner._build_transformer."),
              bullet("Add valid, invalid, null, and immutability tests."),
              bullet("Use the new type in YAML with constructor-matching params."),
              subheading("Add a validator"),
              bullet("Inherit ValidationRule and return a list of messages, not booleans or prints."),
              bullet("Treat missing columns explicitly; silently passing them hides schema drift."),
              bullet("Register the type in rule_map and add rule plus orchestrator tests."),
              subheading("Add an extractor or loader"),
              p("Implement the matching base contract, register it in the appropriate factory/map, isolate credentials from source control, and test failure cleanup. Database loaders should use transactions or idempotent write strategies appropriate to the target."),
              subheading("Production improvements to consider"),
              data_table(["Improvement", "Reason"], [
                  ("Schema evolution policy", "Detect added, removed, or changed source columns deliberately."),
                  ("Secrets manager", "Keep API keys and database credentials out of YAML and Git."),
                  ("Atomic publishing", "Prevent consumers from seeing partially written outputs."),
                  ("Partitioned Parquet", "Improve large analytical scans by date or business key."),
                  ("Central observability", "Send metrics/logs to dashboards and alerts."),
                  ("Data lineage", "Record source-to-output relationships and transformation versions."),
                  ("Incremental processing", "Avoid reprocessing all historical rows on every run."),
              ], [55 * mm, 115 * mm]),
              PageBreak()]

    story += [heading("17", "Glossary and learning checklist"),
              data_table(["Term", "Beginner definition"], [
                  ("Batch", "A bounded collection of records processed together."),
                  ("DataFrame", "A pandas in-memory table with rows and named columns."),
                  ("Schema", "Expected column names and data types."),
                  ("Primary key", "Column or columns intended to uniquely identify a row."),
                  ("Idempotent", "Safe to repeat without creating an incorrect additional effect."),
                  ("Quarantine", "Storage for rejected rows plus their rejection reasons."),
                  ("Validation", "A quality assertion that must hold before publication."),
                  ("Factory", "Code that selects and creates a concrete component from a type name."),
                  ("Dependency injection", "Supplying a required shared object from outside a component."),
                  ("Retry/backoff", "Repeat a failed operation with increasing waits between attempts."),
                  ("Parquet", "A compressed columnar file format designed for analytics."),
                  ("Metric", "A numerical observation about a run, such as row count or duration."),
              ], [42 * mm, 128 * mm]),
              subheading("Can you explain these?"),
              bullet("Why does the project use one interface for many extractor types?"),
              bullet("Why must transformations run in a specific order?"),
              bullet("What is the difference between quarantine and validation?"),
              bullet("Why should loading happen only after validation?"),
              bullet("How do metrics help diagnose a failed run?"),
              bullet("Which files would you inspect after a successful run?"),
              callout("Final mental model", "Configuration describes the job. Factories build components. The orchestrator runs them in order. Quarantine preserves bad rows. Validation protects clean data. Loaders publish results. Tests and metrics make the system trustworthy.", TEAL),
              Spacer(1, 10), p("End of guide", "small")]
    return story


def main():
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    document = GuideDocTemplate(str(OUTPUT))
    document.build(build_story())
    print(OUTPUT)


if __name__ == "__main__":
    main()
