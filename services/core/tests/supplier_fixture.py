"""Labeled supplier variants. Each key is one real supplier; each value is how it shows up in
spend data. Names in different groups are known-distinct and must never merge, including the
deliberately similar ones (Acme Industrial vs Acme Logistics, Globex vs Globex Logistics)."""

GROUPS: dict[str, list[str]] = {
    "acme_industrial": [
        "Acme Industrial Supplies Ltd",
        "ACME INDUSTRIAL SUPPLIES LTD.",
        "Acme Industrial Supplies",
        "acme industrial supplies limited",
        "Acme Industrial  Supplies, Ltd",
        "Acme Industrial Suplies",
    ],
    "acme_logistics": [
        "Acme Logistics Inc",
        "ACME LOGISTICS INC.",
        "Acme Logistics",
        "Acme Logistics, Incorporated",
    ],
    "globex": [
        "Globex Corporation",
        "GLOBEX CORP",
        "Globex Corp.",
        "The Globex Corporation",
        "Globex Corporaton",
    ],
    "globex_logistics": ["Globex Logistics LLC", "GLOBEX LOGISTICS", "Globex Logistics"],
    "initech": [
        "Initech Pvt Ltd",
        "INITECH PRIVATE LIMITED",
        "Initech Pvt. Ltd.",
        "Initech",
        "Initec Pvt Ltd",
    ],
    "umbrella": [
        "Umbrella Chemicals GmbH",
        "UMBRELLA CHEMICALS",
        "Umbrella Chemicals Gmbh.",
        "Umbrela Chemicals GmbH",
    ],
    "wayne_packaging": [
        "Wayne Packaging Inc",
        "WAYNE PACKAGING INC",
        "Wayne Packaging Incorporated",
        "Wayne Packaging",
    ],
    "wayne_enterprises": ["Wayne Enterprises Ltd", "Wayne Enterprises", "WAYNE ENTERPRISES LTD."],
    "stark": [
        "Stark Industries LLC",
        "Stark Industries",
        "STARK INDUSTRIES, L.L.C.",
        "Stark Industires LLC",
    ],
    "hooli": [
        "Hooli Technologies Pty Ltd",
        "HOOLI TECHNOLOGIES",
        "Hooli Technologies",
        "Hooli Technolgies Pty Ltd",
    ],
    "soylent": ["Soylent Foods Co", "SOYLENT FOODS COMPANY", "Soylent Foods", "Soylent Food Co."],
    "tyrell": ["Tyrell Corporation", "TYRELL CORP", "Tyrell Corp.", "Tyrel Corporation"],
}
