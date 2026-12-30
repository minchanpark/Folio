"""Independent small relation probes using new, fictional teaching excerpts."""

import json
from backend import engine, library

CASES = [
    (
        "same",
        "A motif is a recurring short musical idea.",
        "악곡 안에서 반복되는 짧은 음악적 아이디어를 모티프라고 한다.",
    ),
    (
        "prerequisite",
        "A ratio compares two quantities by division.",
        "Before learning map scales you must first understand ratios.",
    ),
    (
        "application",
        "The rule of thirds places a focal point at a grid intersection.",
        "In this portrait, the photographer used the rule of thirds to place the eye near the top left intersection.",
    ),
    (
        "contrast",
        "A fixed rent stays constant regardless of output.",
        "Variable costs increase as more units are produced.",
    ),
    (
        "unknown",
        "A bank holds customer deposits.",
        "The river bank is steep and sandy.",
    ),
    (
        "unknown",
        "Strings vibrate to produce sound.",
        "오늘은 삼각형 넓이를 구하는 공식을 배운다.",
    ),
    (
        "unknown",
        "Musical pitch rises with frequency.",
        "The team's pitch to investors lasted ten minutes.",
    ),
    (
        "same",
        "An eclipse occurs when one celestial body obscures another.",
        "식은 한 천체가 다른 천체를 가리는 천문 현상이다.",
    ),
    (
        "application",
        "Complementary hues in the color wheel create strong contrast.",
        "The poster applies complementary hues by pairing orange lettering with a blue background.",
    ),
    (
        "contrast",
        "Descriptive statistics summarize the observed sample.",
        "Inferential statistics use the sample to draw conclusions about a population.",
    ),
]

if __name__ == "__main__":
    rows = []
    with engine.running():
        for expected, a, b in CASES:
            actual = engine.relation([{"quote": a}, {"quote": b}])
            rows.append(
                {
                    "expected": expected,
                    "prediction": actual,
                    "match": expected == actual,
                }
            )
    print(rows)
    (library.DATA / "relations.json").write_text(json.dumps(rows, indent=2))
