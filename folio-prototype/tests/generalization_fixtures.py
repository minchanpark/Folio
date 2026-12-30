"""Synthetic study notes authored for this benchmark. No real course data."""

# Keys identify fictional documents. The order of the texts sets page numbers.
NOTES = {
    "kiln": (
        "Ceramic workshop",
        [
            "Firing schedule\nThermal shock (열충격) can crack a glazed bowl when "
            "its outside cools faster than the center. Cool the bowl slowly.",
            "Studio checklist\nThe apprentice records the glaze color after firing.",
        ],
    ),
    "glass": (
        "Glass design",
        [
            "Exhibition care\nA display case should have a stable base.",
            "Glassware\n열충격은 유리의 안쪽과 바깥쪽 온도가 갑자기 달라질 때 생긴다. "
            "유리잔을 미지근한 물로 먼저 헹군다.",
        ],
    ),
    "orchard": (
        "Horticulture",
        [
            "Orchard trial\nLeaf area index (LAI) is the ratio of leaf area to "
            "ground area. The pear plot has an LAI of 3.",
        ],
    ),
    "forest": (
        "Forest ecology",
        [
            "Canopy survey\nThe leaf area index at the pine site is 5. "
            "The crew measured it after the summer rains.",
        ],
    ),
    "music": (
        "Music education",
        [
            "Practice log\nListening activity inventory (LAI) lists the pieces "
            "heard by the class. The LAI contains 8 pieces.",
        ],
    ),
    "harbor": (
        "Coastal surveying",
        [
            "Harbor sounding\nTidal range is the vertical difference between "
            "high and low water. At the east pier it is 4 meters.",
        ],
    ),
    "island": (
        "Island geography",
        [
            "Island station\nThe tidal range here is 2 meters. A second survey "
            "will take place in April.",
        ],
    ),
    "boats": (
        "Navigation",
        [
            "Ferry approach\nTidal current is the horizontal motion of water "
            "as the tide changes. The pilot steers against the current.",
        ],
    ),
    "print": (
        "Printmaking",
        [
            "Printing press\nRegistration (정합) aligns the ink layers. "
            "The printer uses two pins to position the paper.",
        ],
    ),
    "museum": (
        "Museum administration",
        [
            "Visitor registration\nRegistration records the names of visitors "
            "before they enter the gallery.",
        ],
    ),
}

# Each judgment concerns a link from one page to another, in the full library.
LINKS = [
    ("bilingual alias", ("kiln", 1), ("glass", 2), True),
    ("reverse alias", ("glass", 2), ("kiln", 1), True),
    ("expansion", ("orchard", 1), ("forest", 1), True),
    ("reverse expansion", ("forest", 1), ("orchard", 1), True),
    ("same phrase", ("harbor", 1), ("island", 1), True),
    ("unrelated page", ("kiln", 1), ("glass", 1), False),
    ("acronym collision", ("orchard", 1), ("music", 1), False),
    ("reverse collision", ("music", 1), ("orchard", 1), False),
    ("related but distinct", ("harbor", 1), ("boats", 1), False),
    ("polysemy", ("print", 1), ("museum", 1), False),
    ("unrelated subject", ("forest", 1), ("museum", 1), False),
]

# A page pair only counts as covered when the link names the intended concept.
CONCEPT_TERMS = {
    "kiln": r"thermal shock|열충격",
    "glass": r"thermal shock|열충격",
    "orchard": r"leaf area index|\bLAI\b|엽면적",
    "forest": r"leaf area index|\bLAI\b|엽면적",
    "harbor": r"tidal range|조차",
}

# Each required fact has alternative phrasings and a page that must support it.
QUESTIONS = [
    {
        "name": "highlight",
        "source": ("kiln", 1),
        "scope": ["kiln", "glass"],
        "selection": "Thermal shock (열충격)",
        "q": "이걸 피하려면 어떻게 해야 해?",
        "facts": [(("kiln", 1), r"천천히|서서히|느리게|slowly|gradually")],
    },
    {
        "name": "ambiguous initials",
        "source": ("music", 1),
        "scope": ["music", "orchard", "forest"],
        "selection": "LAI",
        "q": "What does this stand for here, and how many items are in it?",
        "facts": [
            (("music", 1), r"listening activity inventory"),
            (("music", 1), r"\b(?:8|eight)\b"),
        ],
    },
    {
        "name": "compare values",
        # Regression for incorrect translation of a source entity.
        "exclude": r"사과|오렌지|apple|orange",
        "source": ("orchard", 1),
        "other": ("forest", 1),
        "scope": ["orchard", "forest", "music"],
        "q": "여기랑 저기 수치가 어떻게 달라?",
        "facts": [
            (("orchard", 1), r"(?<!\d)3(?!\d)|세 배|\bthree\b"),
            (("forest", 1), r"(?<!\d)5(?!\d)|다섯 배|\bfive\b"),
        ],
    },
    {
        "name": "compare meaning",
        "source": ("harbor", 1),
        "other": ("boats", 1),
        "scope": ["harbor", "boats", "island"],
        "q": "Are these the same thing? Explain the difference in English.",
        "facts": [
            (("harbor", 1), r"vertical|height|high.{0,40}low|수직|높이"),
            (("boats", 1), r"horizontal|sideways|수평|가로"),
        ],
    },
]

# Neither the comparison file nor the expected evidence is sent to the model.
QUESTIONS.extend(
    [
        {
            "name": "retrieve across subjects",
            "source": ("harbor", 1),
            "scope": list(NOTES),
            "q": "섬 관측소 자료를 찾아서, 거기서 관찰한 조차는 몇 미터인지 알려줘.",
            "facts": [(("island", 1), r"2\s*(?:미터|m)|two meters")],
        },
        {
            "name": "find Korean passage",
            "source": ("kiln", 1),
            "scope": list(NOTES),
            "q": "이 현상을 막으려면 유리잔은 어떤 물로 먼저 헹궈야 한다고 다른 자료에서 말해?",
            "facts": [(("glass", 2), r"미지근|lukewarm|tepid")],
        },
    ]
)
