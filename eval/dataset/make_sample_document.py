#!/usr/bin/env python3
"""Generate the synthetic evaluation document.

The text below is the single source of truth for eval/dataset/golden_dataset.json:
every fact a question targets is planted here on a known page, and every fact an
out-of-scope question targets is deliberately absent.

Facts are planted on fixed pages so citation accuracy can be scored:
  page 1  abstract + introduction     page 4  results
  page 2  definitions                 page 5  Cascade-7 algorithm
  page 3  data & methodology          page 6  limitations

Requires: pip install reportlab   (only needed to regenerate the PDF;
the generated sample_document.pdf is committed to the repo.)
"""
from pathlib import Path

from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer

HERE = Path(__file__).resolve().parent
OUT = HERE / "sample_document.pdf"

TITLE = "StreamMesh: Real-Time Anomaly Detection in Industrial Sensor Networks"
META = "Technical Report \u00b7 Northgate Institute of Technology \u00b7 October 2025"

# (style, text) — styles: "title", "meta", "h2", "body"
CONTENT = [
    # ---------------- page 1 ----------------
    ("title", TITLE),
    ("meta", META),
    ("h2", "Abstract"),
    ("body",
     "StreamMesh is a real-time anomaly detection system for industrial sensor networks, "
     "released as version 2.4 in October 2025. The system processes 1.2 million sensor "
     "readings per hour on a single commodity edge gateway and flags faulty equipment "
     "before it fails. In evaluation, StreamMesh achieved a precision of 94.2% and a "
     "recall of 91.8% against expert-labeled incidents. Detection is performed by the "
     "Cascade-7 algorithm, a two-stage detector described in detail in Section 5. This "
     "report documents the data, the methodology, the results, and the current "
     "limitations of the system."),
    ("h2", "1. Introduction"),
    ("body",
     "Factories generate continuous streams of temperature, vibration, and acoustic data "
     "from machines on the shop floor. Traditional threshold alarms fire too late and "
     "produce too many false positives. StreamMesh was built at the Northgate Institute "
     "of Technology to close this gap. The system is designed for edge deployment: all "
     "inference happens on the factory network, and no raw readings leave the premises."),
    PageBreak(),
    # ---------------- page 2 ----------------
    ("h2", "2. Background and Definitions"),
    ("body",
     "Sensor drift is the gradual change in a sensor's calibration over time, which "
     "causes readings to deviate from the true physical value even when conditions are "
     "stable."),
    ("body",
     "The cold-start window is the first 15 minutes after a device boots, during which "
     "readings are discarded because the sensor has not yet stabilized."),
    ("body",
     "An anomaly score is a normalized value between 0 and 1 that expresses how strongly "
     "a reading deviates from learned behavior. Scores above the decision threshold are "
     "reported as anomalies. The decision threshold, denoted tau, is set to 0.73."),
    ("body",
     "False positives are readings incorrectly flagged as anomalies. Missed anomalies are "
     "faults that the system fails to flag."),
    PageBreak(),
    # ---------------- page 3 ----------------
    ("h2", "3. Data and Methodology"),
    ("body",
     "Experiments use the MILL-19 industrial sensor corpus, which contains 1.2 million "
     "readings collected from 42 machines on a bearing test rig. Each reading carries "
     "three feature families: temperature, vibration, and acoustic emission."),
    ("body",
     "The corpus is split 80% for training and 20% for testing. The model was trained "
     "with a batch size of 512, a learning rate of 0.003, and 30 epochs on a single "
     "NVIDIA A100 GPU in approximately 6 hours. Labels were produced by two maintenance "
     "engineers who independently reviewed each incident window."),
    PageBreak(),
    # ---------------- page 4 ----------------
    ("h2", "4. Results"),
    ("body",
     "StreamMesh reaches a precision of 94.2%, a recall of 91.8%, and an F1 score of "
     "93.0% on the held-out test split. The system processes each reading with a 95th "
     "percentile latency of 180 milliseconds, fast enough to warn operators before a "
     "machine part degrades."),
    ("body",
     "The Isolation Forest baseline reaches only 81.5% F1 under the same protocol. "
     "Removing the vibration features drops recall from 91.8% to 84.6%, confirming that "
     "vibration carries most of the fault signal."),
    PageBreak(),
    # ---------------- page 5 ----------------
    ("h2", "5. The Cascade-7 Algorithm"),
    ("body",
     "Cascade-7 is a two-stage detector. Stage 1 is a lightweight gradient-boosted filter "
     "that scores every reading. Stage 2 is a transformer with 4 attention heads operating "
     "over a window of 64 readings, invoked only for suspicious readings."),
    ("body",
     "The gate between the stages, called G2, forwards only readings with a preliminary "
     "score above 0.40. An early-exit mechanism skips Stage 2 entirely for 63% of all "
     "readings, which is why the overall latency stays low even though Stage 2 is "
     "expensive."),
    PageBreak(),
    # ---------------- page 6 ----------------
    ("h2", "6. Limitations and Future Work"),
    ("body",
     "StreamMesh has not been evaluated on outdoor sensor deployments, and results should "
     "not be generalized to that setting. The current release assumes a fixed sensor "
     "layout per machine and requires a two-week calibration period."),
    ("body",
     "Future work includes federated learning across factories and support for wireless "
     "sensor meshes."),
]

STYLES = {
    "title": ParagraphStyle("t", fontName="Helvetica-Bold", fontSize=17, leading=22, spaceAfter=10),
    "meta": ParagraphStyle("m", fontName="Helvetica", fontSize=10, leading=14, spaceAfter=16, textColor="#555555"),
    "h2": ParagraphStyle("h", fontName="Helvetica-Bold", fontSize=13, leading=17, spaceBefore=12, spaceAfter=6),
    "body": ParagraphStyle("b", fontName="Helvetica", fontSize=10.5, leading=15, spaceAfter=8),
}


def build() -> None:
    doc = SimpleDocTemplate(str(OUT), pagesize=letter,
                            title=TITLE, author="Northgate Institute of Technology")
    story = []
    for item in CONTENT:
        if isinstance(item, PageBreak):
            story.append(item)
            continue
        style, text = item
        story.append(Paragraph(text, STYLES[style]))
        if style == "title":
            story.append(Spacer(1, 2))
    doc.build(story)
    print(f"wrote {OUT}")


if __name__ == "__main__":
    build()
