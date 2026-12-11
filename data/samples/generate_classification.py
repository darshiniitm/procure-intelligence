"""Writes the default 3-level taxonomy and the labeled classification fixture (300 lines).
Run: python generate_classification.py   (deterministic; commit the outputs)"""

import csv
import random
from pathlib import Path

HERE = Path(__file__).parent
TAXONOMY_OUT = HERE.parents[1] / "services/core/core/classify/default_taxonomy.csv"

# L1 -> L2 -> L3 -> six labeled descriptions as they appear in real spend data.
T: dict[tuple[str, str], dict[tuple[str, str], dict[tuple[str, str], list[str]]]] = {
    ("10", "Raw Materials"): {
        ("10.10", "Metals"): {
            ("10.10.10", "Steel & Iron"): [
                "HR steel coil 2mm IS2062", "MS flat bar 50x6 mm", "Stainless steel sheet 304 1.5mm",
                "Cold rolled steel strip", "TMT rebar Fe500 12mm", "Cast iron ingots grade 25",
            ],
            ("10.10.20", "Aluminium & Non-ferrous"): [
                "Aluminium extrusion 6063 profile", "Copper rod 8mm electrolytic", "Brass bar hex 20mm",
                "Aluminium sheet 5052 3mm", "Zinc ingot 99.95%", "Copper busbar 40x5",
            ],
        },
        ("10.20", "Plastics & Chemicals"): {
            ("10.20.10", "Plastic Resins"): [
                "HDPE granules injection grade", "Polypropylene homopolymer PP resin", "ABS resin natural 25kg bag",
                "PVC compound for cable sheathing", "Nylon 6 pellets glass filled", "PET resin bottle grade",
            ],
            ("10.20.20", "Industrial Chemicals"): [
                "Caustic soda flakes 25kg", "Isopropyl alcohol 99% drum", "Hydrochloric acid 33% tanker",
                "Sodium hypochlorite 10% solution", "Epoxy resin and hardener kit", "Industrial solvent toluene 200L",
            ],
        },
        ("10.30", "Other Raw Materials"): {
            ("10.30.10", "Wood & Paper"): [
                "Plywood 18mm BWP grade", "Kraft paper roll 120gsm", "Pine timber 2x4 kiln dried",
                "MDF board 12mm", "Paper pulp board 300gsm", "Teak wood planks 1 inch",
            ],
            ("10.30.20", "Textiles"): [
                "Cotton fabric 40s grey", "Polyester yarn 150D", "Denim fabric 12oz indigo",
                "Canvas cloth heavy duty", "Nylon webbing 25mm roll", "Jute fabric hessian",
            ],
        },
    },
    ("20", "Components & Parts"): {
        ("20.10", "Fasteners & Hardware"): {
            ("20.10.10", "Bolts, Nuts & Screws"): [
                "Hex bolt M10 x 50 zinc plated", "SS nut M8 DIN934", "Self tapping screws 4.2x25 box 500",
                "Socket head cap screw M6x20", "Washer flat M12 pack of 1000", "Anchor bolt 16x150 mm",
            ],
            ("20.10.20", "Bearings & Seals"): [
                "Deep groove ball bearing 6205-2RS", "Oil seal 35x52x7 NBR", "Taper roller bearing 32008",
                "O-ring kit metric 382 pcs", "Pillow block bearing UCP206", "Mechanical seal 40mm John Crane type",
            ],
        },
        ("20.20", "Electrical & Electronic Components"): {
            ("20.20.10", "Cables & Wiring"): [
                "PVC insulated copper cable 2.5 sqmm 90m", "Cat6 UTP cable 305m box", "Control cable 4 core 1.5 sqmm",
                "Armoured power cable 3.5C x 95 sqmm", "Wiring harness assembly model X2", "Cable lugs copper 25 sqmm",
            ],
            ("20.20.20", "Electronic Components"): [
                "SMD resistor 10k 0603 reel 5000", "PCB 4 layer assembly rev C", "Microcontroller STM32F407 tray",
                "Capacitor electrolytic 470uF 25V", "Relay 24VDC 10A DPDT", "LED driver 40W constant current",
            ],
        },
        ("20.30", "Mechanical Components"): {
            ("20.30.10", "Motors & Pumps"): [
                "3 phase induction motor 5HP 1440rpm", "Centrifugal pump 2 inch 1HP", "Submersible pump 3HP borewell",
                "Gear motor 0.5kW 30rpm", "Hydraulic gear pump 20cc", "VFD for 7.5kW motor",
            ],
            ("20.30.20", "Valves & Fittings"): [
                "Ball valve SS 1 inch BSP", "Pneumatic solenoid valve 5/2 24V", "Gate valve flanged DN100",
                "Hydraulic hose 1/2 inch with fittings", "Check valve brass 3/4 inch", "Pipe elbow 90 deg SS 2 inch",
            ],
        },
    },
    ("30", "Packaging"): {
        ("30.10", "Primary Packaging"): {
            ("30.10.10", "Bottles & Containers"): [
                "PET bottle 500ml clear with cap", "Glass jar 250ml twist off", "HDPE jerrycan 20L",
                "Aluminium can 330ml empty", "Plastic tub 1kg with lid", "Sachet pouch spout 200ml",
            ],
            ("30.10.20", "Labels & Film"): [
                "Self adhesive labels 100x50 roll", "Shrink sleeve printed 60 micron", "BOPP film 20 micron plain",
                "Barcode thermal labels 4x6 roll", "Stretch film roll 500mm 23 micron", "Holographic seal stickers",
            ],
        },
        ("30.20", "Secondary Packaging"): {
            ("30.20.10", "Corrugated Boxes"): [
                "Corrugated box 40x30x25 5 ply", "Carton 3 ply 24x18x12 printed", "Die cut mailer box e-flute",
                "Shipping box 60x40x40 double wall", "Master carton 5 ply heavy duty", "Corrugated partition inserts",
            ],
            ("30.20.20", "Pallets & Wrap"): [
                "Wooden pallet 1200x1000 heat treated", "Pallet wrap 500mm", "Bubble wrap roll 50m",
                "Plastic pallet HDPE 1200x800", "Strapping PP band 12mm roll", "Edge protectors 1m",
            ],
        },
    },
    ("40", "Maintenance, Repair & Operations"): {
        ("40.10", "Tools & Equipment"): {
            ("40.10.10", "Hand & Power Tools"): [
                "Steel hammer 500g", "Cordless drill 18V kit", "Angle grinder 4 inch 850W",
                "Spanner set 8-32mm combination", "Torque wrench 40-200Nm", "Cutting disc 4 inch pack of 50",
            ],
            ("40.10.20", "Safety Equipment (PPE)"): [
                "Safety gloves M", "Safety helmet yellow ISI", "Safety shoes steel toe size 9",
                "Earplugs corded box 100", "Hi-vis jacket reflective L", "Fire extinguisher ABC 4kg refill",
            ],
        },
        ("40.20", "Maintenance Supplies"): {
            ("40.20.10", "Lubricants & Greases"): [
                "Hydraulic oil ISO 68 210L", "Lithium grease EP2 18kg", "Gear oil 220 20L pail",
                "Engine oil 15W40 5L", "WD-40 spray 400ml carton", "Cutting coolant concentrate 20L",
            ],
            ("40.20.20", "Cleaning & Janitorial Supplies"): [
                "Floor cleaner concentrate 5L", "Mop head microfiber pack of 10", "Garbage bags 30L roll 30",
                "Hand sanitizer 500ml pump", "Toilet tissue rolls carton", "Degreaser industrial 20L",
            ],
        },
        ("40.30", "Repair Services"): {
            ("40.30.10", "Equipment Repair"): [
                "Annual maintenance contract compressor", "Repair of hydraulic press cylinder", "Forklift servicing labour 500 hrs",
                "Motor rewinding 10HP", "CNC machine breakdown service call", "Conveyor belt splicing and repair",
            ],
            ("40.30.20", "Calibration & Testing"): [
                "Calibration of pressure gauges", "NABL calibration certificate torque tools", "Third party load test crane",
                "Material testing lab charges", "Weighing scale calibration annual", "Thermography inspection of panels",
            ],
        },
    },
    ("50", "Logistics & Transportation"): {
        ("50.10", "Freight"): {
            ("50.10.10", "Road Freight"): [
                "FTL Mumbai to Pune 20T truck", "Road freight charges invoice month", "LTL shipment Delhi to Jaipur",
                "Truck hire 32ft MXL one way", "Trailer detention charges", "Inter-state transport charges",
            ],
            ("50.10.20", "Ocean & Air Freight"): [
                "Ocean freight 40ft container Nhava Sheva to Rotterdam", "Air freight 450kg BLR to FRA", "Container demurrage charges",
                "Customs clearance and CHA fees", "FCL shipment Chennai to Singapore", "Airway bill handling charges",
            ],
        },
        ("50.20", "Warehousing & Courier"): {
            ("50.20.10", "Warehousing"): [
                "Warehouse rent 5000 sqft monthly", "Third party storage pallet positions", "3PL handling charges inbound",
                "Cold storage charges", "Bonded warehouse fees", "Pick and pack services",
            ],
            ("50.20.20", "Courier & Parcel"): [
                "Courier charges DHL express", "FedEx international parcel", "Blue Dart document shipments",
                "Speed post charges", "Last mile delivery charges", "Parcel postage monthly",
            ],
        },
    },
    ("60", "Energy & Utilities"): {
        ("60.10", "Fuel"): {
            ("60.10.10", "Diesel & Petrol"): [
                "Diesel (bulk)", "Petrol for company vehicles", "HSD supply tanker 10KL",
                "Fuel card charges monthly", "Diesel for genset", "Unleaded fuel fleet",
            ],
            ("60.10.20", "Natural Gas & LPG"): [
                "LPG cylinders 19kg commercial", "Piped natural gas bill", "CNG supply forklift",
                "Propane bulk delivery", "Industrial LPG 47.5kg", "PNG consumption charges plant",
            ],
        },
        ("60.20", "Power & Water"): {
            ("60.20.10", "Electricity"): [
                "Electricity bill plant 2 month", "Power purchase agreement units", "Grid power charges kWh",
                "Solar rooftop energy purchase", "Demand charges HT connection", "Utility electricity invoice",
            ],
            ("60.20.20", "Water & Waste"): [
                "Water supply charges", "Industrial waste disposal charges", "Effluent treatment plant chemicals and service",
                "Hazardous waste pickup", "Scrap and trash removal monthly", "Sewage tanker service",
            ],
        },
    },
    ("70", "IT & Telecom"): {
        ("70.10", "Software"): {
            ("70.10.10", "SaaS Subscriptions"): [
                "Slack workspace annual subscription", "Salesforce licences per seat monthly", "Zoom Pro subscription",
                "Google Workspace business plan", "Atlassian Jira cloud users", "Notion team plan",
            ],
            ("70.10.20", "Software Licences"): [
                "AutoCAD perpetual licence", "Microsoft Office 2021 volume licence", "SolidWorks professional licence",
                "Antivirus enterprise licence 200 nodes", "SQL Server standard core licence", "Adobe Acrobat Pro one-time",
            ],
        },
        ("70.20", "Hardware"): {
            ("70.20.10", "Computers & Laptops"): [
                "Dell Latitude 5440 laptop", "HP EliteDesk desktop i5", "MacBook Air M3 13 inch",
                "Monitor 24 inch IPS", "Lenovo ThinkPad T14", "Docking station USB-C",
            ],
            ("70.20.20", "Networking Equipment"): [
                "Cisco 24 port managed switch", "Wi-Fi access point Ubiquiti U6", "Fortinet firewall 60F",
                "Network rack 42U", "SFP+ transceiver 10G", "Structured cabling and patch panels",
            ],
        },
        ("70.30", "Telecom & IT Services"): {
            ("70.30.10", "Mobile & Internet"): [
                "Leased line 100Mbps monthly", "Postpaid mobile plan corporate", "Broadband internet charges",
                "SIM data plans fleet", "ILL bandwidth charges", "Landline and PRI telephone rental",
            ],
            ("70.30.20", "IT Support & Consulting"): [
                "Managed IT services monthly retainer", "ERP implementation consulting days", "Cloud hosting AWS invoice",
                "Helpdesk outsourcing charges", "Penetration testing engagement", "Software development outsourcing sprint",
            ],
        },
    },
    ("80", "Professional Services"): {
        ("80.10", "Consulting & Legal"): {
            ("80.10.10", "Management Consulting"): [
                "Strategy consulting engagement phase 1", "Operations improvement advisory", "Market research study fee",
                "Business process consulting retainer", "Procurement transformation advisory", "Due diligence advisory fees",
            ],
            ("80.10.20", "Legal Services"): [
                "Legal retainer fees", "Trademark registration and filing", "Contract drafting counsel charges",
                "Litigation fees advocate", "Company secretarial services", "Patent filing attorney fees",
            ],
        },
        ("80.20", "Finance & HR Services"): {
            ("80.20.10", "Audit & Accounting"): [
                "Statutory audit fees FY", "Tax advisory and return filing", "Bookkeeping outsourced monthly",
                "Internal audit services", "GST compliance services", "Transfer pricing study",
            ],
            ("80.20.20", "Recruitment & Staffing"): [
                "Recruitment agency fee 15% CTC", "Contract staffing manpower supply", "Executive search retainer",
                "Temp labour supply for packing", "Campus hiring services", "Payroll processing services",
            ],
        },
        ("80.30", "Insurance"): {
            ("80.30.10", "Insurance"): [
                "Fire and burglary policy premium", "Group health insurance premium", "Marine cargo insurance annual",
                "Directors and officers liability cover", "Vehicle fleet insurance renewal", "Workmen compensation policy",
            ],
        },
    },
    ("90", "Facilities & Office"): {
        ("90.10", "Office"): {
            ("90.10.10", "Office Supplies"): [
                "A4 copier paper 75gsm 500 sheets", "Ballpoint pens box of 50", "Printer toner cartridge HP 26A",
                "Stapler and pins assorted", "Whiteboard markers pack", "File folders and stationery",
            ],
            ("90.10.20", "Furniture"): [
                "Ergonomic office chair mesh back", "Office desk 1.5m with drawer", "Conference table 10 seater",
                "Steel almirah 4 door", "Visitor chairs set of 4", "Reception sofa 3 seater",
            ],
        },
        ("90.20", "Facilities"): {
            ("90.20.10", "Rent & Leasing"): [
                "Office rent monthly", "Lease rental plant premises", "Co-working space seats monthly",
                "Equipment lease payment", "Warehouse lease annual escalation", "Car lease rental executive",
            ],
            ("90.20.20", "Security Services"): [
                "Security guards manpower monthly", "CCTV AMC annual", "Access control system installation",
                "Fire alarm panel maintenance", "Patrol and guarding services", "Visitor management system subscription",
            ],
            ("90.20.30", "Facility Cleaning Services"): [
                "Housekeeping services monthly", "Pest control quarterly contract", "Deep cleaning of factory floor",
                "Gardening and landscaping services", "Window cleaning facade service", "Canteen housekeeping staff",
            ],
        },
    },
    ("95", "Marketing & Travel"): {
        ("95.10", "Marketing"): {
            ("95.10.10", "Advertising & Media"): [
                "Google Ads campaign spend", "Facebook and Instagram ads", "Newspaper advertisement insertion",
                "Outdoor hoarding rental", "LinkedIn sponsored content", "Radio spots festive campaign",
            ],
            ("95.10.20", "Events & Printing"): [
                "Trade show booth fabrication", "Brochure printing 5000 copies", "Corporate event catering and venue",
                "Exhibition stall space charges", "Branded merchandise t-shirts", "Banner and standee printing",
            ],
        },
        ("95.20", "Travel"): {
            ("95.20.10", "Air Travel"): [
                "Air ticket BLR to DEL business", "Airline tickets Emirates return", "Flight booking charges travel desk",
                "Indigo corporate fares", "Air India domestic tickets", "International flight London return",
            ],
            ("95.20.20", "Hotels & Accommodation"): [
                "Hotel stay Taj Mumbai 3 nights", "Marriott accommodation conference", "Guest house charges visiting team",
                "Serviced apartment monthly", "Hotel booking Singapore", "Business hotel room Pune",
            ],
        },
    },
}
SUPPLIERS = [
    "Apex Trading Co", "Meridian Supplies", "Northwind Traders", "Sunrise Enterprises", "BlueOak Partners",
    "Crescent Industries", "Summit Services", "Pioneer Vendors", "Harbor Group", "Lakeside Associates",
]


def main() -> None:
    rows = []
    for (c1, n1), l2s in T.items():
        rows.append((c1, n1, 1, ""))
        for (c2, n2), l3s in l2s.items():
            rows.append((c2, n2, 2, c1))
            for (c3, n3), _ in l3s.items():
                rows.append((c3, n3, 3, c2))
    with open(TAXONOMY_OUT, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["code", "name", "level", "parent_code"])
        w.writerows(rows)
    rnd = random.Random(7)
    lines = [
        (d, rnd.choice(SUPPLIERS), c3)
        for l2s in T.values()
        for l3s in l2s.values()
        for (c3, _), descs in l3s.items()
        for d in descs
    ]
    rnd.shuffle(lines)
    with open(HERE / "classification_labeled.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["description", "supplier", "l3_code"])
        w.writerows(lines)
    n3 = sum(1 for r in rows if r[2] == 3)
    print(f"taxonomy: {len(rows)} nodes, {n3} leaf categories; fixture: {len(lines)} lines")


if __name__ == "__main__":
    main()
