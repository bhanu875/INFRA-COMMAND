import datetime
from decimal import Decimal
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone
from django.utils.text import slugify

from governance.models import Contractor, ShowCauseNotice, CitizenVerification
from monitor.models import AreaProject, MilestoneStage, SubTask, InspectionLog, PlannedAudit
from analytics.models import SimulationScenario, FundTrancheRelease


class Command(BaseCommand):
    help = "Seeds database across monitor, analytics, and governance apps for SIH26103."

    def handle(self, *args, **options):
        self.stdout.write(self.style.NOTICE("Clearing existing infrastructure monitor, analytics, and governance data..."))

        with transaction.atomic():
            PlannedAudit.objects.all().delete()
            CitizenVerification.objects.all().delete()
            ShowCauseNotice.objects.all().delete()
            SimulationScenario.objects.all().delete()
            FundTrancheRelease.objects.all().delete()
            InspectionLog.objects.all().delete()
            SubTask.objects.all().delete()
            MilestoneStage.objects.all().delete()
            AreaProject.objects.all().delete()
            Contractor.objects.all().delete()

            self.stdout.write(self.style.SUCCESS("Existing records wiped clean."))

            # ------------------------------------------------------------------
            # 1. Create Contractors (governance.Contractor)
            # ------------------------------------------------------------------
            self.stdout.write("Creating contractors...")
            contractors_data = [
                {
                    "name": "Apex Infra Engineering Ltd",
                    "registration_id": "INF-APX-2021-09",
                    "contact_person": "Rajesh Sharma",
                    "phone": "+91 98201 12345",
                    "email": "contact@apexinfra.in",
                    "reliability_score": 92,
                    "quality_rating": Decimal("4.75"),
                    "is_blacklisted": False,
                },
                {
                    "name": "Larsen & Buildwell Pvt Ltd",
                    "registration_id": "INF-LNB-2019-44",
                    "contact_person": "Pooja Verma",
                    "phone": "+91 98450 67890",
                    "email": "projects@lnbuildwell.com",
                    "reliability_score": 88,
                    "quality_rating": Decimal("4.50"),
                    "is_blacklisted": False,
                },
                {
                    "name": "Vanguard Civic Projects",
                    "registration_id": "INF-VCP-2022-11",
                    "contact_person": "Anand Deshmukh",
                    "phone": "+91 97110 33445",
                    "email": "operations@vanguardcivic.org",
                    "reliability_score": 64,
                    "quality_rating": Decimal("3.20"),
                    "is_blacklisted": False,
                },
                {
                    "name": "Navodaya Urban Lifelines",
                    "registration_id": "INF-NUL-2020-78",
                    "contact_person": "Vikramaditya Rao",
                    "phone": "+91 99001 55667",
                    "email": "corp@navodayalifelines.co.in",
                    "reliability_score": 76,
                    "quality_rating": Decimal("3.90"),
                    "is_blacklisted": False,
                },
            ]

            contractor_map = {}
            for c_data in contractors_data:
                c = Contractor.objects.create(**c_data)
                contractor_map[c.registration_id] = c

            # ------------------------------------------------------------------
            # 2. Define 6 Projects across zones and sectors
            # ------------------------------------------------------------------
            projects_data = [
                # Project 1: Delayed
                {
                    "title": "East Corridor Elevated Expressway Phase II",
                    "project_code": "PRJ-ECE-01",
                    "public_slug": "prj-ece-01-east-corridor-expressway",
                    "area_zone": "East Corridor",
                    "sector": "Roads & Bridges",
                    "contractor": contractor_map["INF-APX-2021-09"],
                    "chief_engineer": "Dr. Sunita Kulkarni",
                    "location_landmark": "Bypass Junction at Km 14.5",
                    "sanctioned_budget_cr": Decimal("320.00"),
                    "released_funds_cr": Decimal("260.00"),
                    "spent_funds_cr": Decimal("240.00"),
                    "physical_progress_pct": Decimal("54.00"),
                    "start_date": datetime.date(2025, 3, 1),
                    "target_deadline": datetime.date(2026, 9, 15),  # Delayed
                    "status": "Delayed",
                    "daily_penalty_rate_lakhs": Decimal("1.50"),
                    "milestones": [
                        {"order": 1, "title": "Topographical Survey & Utility Diversion", "progress": 100, "blocked": False, "reason": ""},
                        {"order": 2, "title": "Piling & Substructure Foundation", "progress": 100, "blocked": False, "reason": ""},
                        {"order": 3, "title": "Precast Girder Erection & Pier Caps", "progress": 70, "blocked": False, "reason": ""},
                        {"order": 4, "title": "Deck Slab Casting & Bituminous Surfacing", "progress": 0, "blocked": False, "reason": ""},
                        {"order": 5, "title": "Signage, Lighting & Load Testing", "progress": 0, "blocked": False, "reason": ""},
                    ],
                    "tranches": [
                        (1, Decimal("80.00"), Decimal("0.00"), True, "Released", datetime.date(2025, 3, 15)),
                        (2, Decimal("100.00"), Decimal("30.00"), True, "Released", datetime.date(2025, 8, 20)),
                        (3, Decimal("80.00"), Decimal("65.00"), False, "Pending Milestone", None),
                        (4, Decimal("60.00"), Decimal("100.00"), False, "Pending Milestone", None),
                    ],
                    "inspections": [
                        {
                            "inspector_name": "A. K. Mehta (SE)",
                            "inspection_date": datetime.date(2026, 8, 10),
                            "physical_pct_recorded": Decimal("50.00"),
                            "site_condition_tag": "Delayed Girder Delivery",
                            "remarks": "Girder supplier experienced fabrication backlogs. Secondary yard mobilization required.",
                        },
                        {
                            "inspector_name": "R. C. Trivedi (CE)",
                            "inspection_date": datetime.date(2026, 10, 5),
                            "physical_pct_recorded": Decimal("54.00"),
                            "site_condition_tag": "Slow Work Pace",
                            "remarks": "Project deadline missed on Sept 15. Liquidated damages notice issued under Clause 14.",
                        },
                    ],
                    "notice": {
                        "notice_number": "SCN-2026-ECE-01",
                        "violation_type": "Delay Overrun",
                        "delay_days_cited": 61,
                        "penalty_lakhs": Decimal("91.50"),
                        "official_remarks": "Failure to complete precast girder erection by scheduled date of September 15, 2026. Cumulative liquidated damages of ₹91.50 Lakhs accrued.",
                        "response_deadline": datetime.date(2026, 11, 30),
                    },
                    "citizens": [
                        ("Rohan Deshmukh", "Km 14 Bypass Settlement", "Site Idle / No Workers", "No cranes or workers visible at pier 14 for the last 10 days."),
                    ]
                },

                # Project 2: Delayed + >25% Fund Mismatch (Financial 80% vs Physical 48% -> Gap 32%)
                {
                    "title": "South Zone Deep Aquifer & Water Purification Grid",
                    "project_code": "PRJ-SWA-02",
                    "public_slug": "prj-swa-02-south-zone-aquifer-grid",
                    "area_zone": "South Zone",
                    "sector": "Water Supply",
                    "contractor": contractor_map["INF-VCP-2022-11"],
                    "chief_engineer": "Harishankar Iyer",
                    "location_landmark": "Krishna River Sub-Basin Intake Plant",
                    "sanctioned_budget_cr": Decimal("150.00"),
                    "released_funds_cr": Decimal("130.00"),
                    "spent_funds_cr": Decimal("120.00"),
                    "physical_progress_pct": Decimal("48.00"),
                    "start_date": datetime.date(2025, 6, 15),
                    "target_deadline": datetime.date(2026, 10, 31),  # Delayed
                    "status": "Delayed",
                    "daily_penalty_rate_lakhs": Decimal("0.85"),
                    "milestones": [
                        {"order": 1, "title": "Intake Well & Raw Water Conduit Survey", "progress": 100, "blocked": False, "reason": ""},
                        {"order": 2, "title": "Water Treatment Plant (WTP) Civil Works", "progress": 100, "blocked": False, "reason": ""},
                        {"order": 3, "title": "High-Pressure Filtration Membranes Installation", "progress": 40, "blocked": False, "reason": ""},
                        {"order": 4, "title": "Trunk Pipeline Distribution to Municipal Zones", "progress": 0, "blocked": False, "reason": ""},
                        {"order": 5, "title": "Telemetry, SCADA Calibration & Water Quality Testing", "progress": 0, "blocked": False, "reason": ""},
                    ],
                    "tranches": [
                        (1, Decimal("40.00"), Decimal("0.00"), True, "Released", datetime.date(2025, 6, 25)),
                        (2, Decimal("50.00"), Decimal("30.00"), True, "Released", datetime.date(2025, 11, 10)),
                        (3, Decimal("40.00"), Decimal("65.00"), False, "Locked - Audit Hold", None),  # Locked due to mismatch!
                        (4, Decimal("20.00"), Decimal("100.00"), False, "Pending Milestone", None),
                    ],
                    "inspections": [
                        {
                            "inspector_name": "S. G. Nambiar",
                            "inspection_date": datetime.date(2026, 9, 20),
                            "physical_pct_recorded": Decimal("45.00"),
                            "site_condition_tag": "Audit Mismatch Warning",
                            "remarks": "Financial utilization stands at 80% while membrane assemblies are missing on site. Fund audit hold recommended.",
                        },
                    ],
                    "notice": {
                        "notice_number": "SCN-2026-SWA-02",
                        "violation_type": "Fund Mismatch",
                        "delay_days_cited": 15,
                        "penalty_lakhs": Decimal("12.75"),
                        "official_remarks": "32% discrepancy between financial spend and physical execution. Advance billing without site delivery under review.",
                        "response_deadline": datetime.date(2026, 12, 5),
                    },
                    "citizens": [
                        ("Sunil Joshi", "Krishna Nagar Outskirts", "Quality Issue Spotted", "Trench excavation has partially caved in near village road without barricading."),
                    ]
                },

                # Project 3: Blocked
                {
                    "title": "West Industrial Smart Grid & Substation Automation",
                    "project_code": "PRJ-WIS-03",
                    "public_slug": "prj-wis-03-west-industrial-smart-grid",
                    "area_zone": "West Industrial",
                    "sector": "Smart Power Grid",
                    "contractor": contractor_map["INF-LNB-2019-44"],
                    "chief_engineer": "Manish Tewari",
                    "location_landmark": "MIDC Sector 4 Substation Hub",
                    "sanctioned_budget_cr": Decimal("210.00"),
                    "released_funds_cr": Decimal("110.00"),
                    "spent_funds_cr": Decimal("75.00"),
                    "physical_progress_pct": Decimal("32.00"),
                    "start_date": datetime.date(2026, 1, 10),
                    "target_deadline": datetime.date(2027, 4, 30),
                    "status": "Blocked",
                    "daily_penalty_rate_lakhs": Decimal("0.60"),
                    "milestones": [
                        {"order": 1, "title": "Feasibility Study & GIS Feeder Mapping", "progress": 100, "blocked": False, "reason": ""},
                        {"order": 2, "title": "Substation Foundation & Control Building", "progress": 60, "blocked": False, "reason": ""},
                        {
                            "order": 3,
                            "title": "Gas Insulated Switchgear (GIS) 220kV Supply & Erection",
                            "progress": 0,
                            "blocked": True,
                            "reason": "Clearance stalled due to right-of-way litigation and pending environmental aviation radar buffer clearance."
                        },
                        {"order": 4, "title": "Automated Metering Infrastructure (AMI) Rollout", "progress": 0, "blocked": False, "reason": ""},
                        {"order": 5, "title": "SCADA Integration & Grid Stabilization Trial", "progress": 0, "blocked": False, "reason": ""},
                    ],
                    "tranches": [
                        (1, Decimal("60.00"), Decimal("0.00"), True, "Released", datetime.date(2026, 1, 20)),
                        (2, Decimal("50.00"), Decimal("30.00"), True, "Released", datetime.date(2026, 5, 12)),
                        (3, Decimal("55.00"), Decimal("65.00"), False, "Locked - Audit Hold", None),  # Locked due to block
                        (4, Decimal("45.00"), Decimal("100.00"), False, "Pending Milestone", None),
                    ],
                    "inspections": [
                        {
                            "inspector_name": "Devendra Joshi",
                            "inspection_date": datetime.date(2026, 7, 18),
                            "physical_pct_recorded": Decimal("32.00"),
                            "site_condition_tag": "Work Suspended",
                            "remarks": "Substation yard is locked following civil court stay order on transmission line easement.",
                        }
                    ],
                    "notice": {
                        "notice_number": "SCN-2026-WIS-03",
                        "violation_type": "Delay Overrun",
                        "delay_days_cited": 0,
                        "penalty_lakhs": Decimal("0.00"),
                        "official_remarks": "Unexcused stoppage on Stage 3 GIS Switchgear without timely escalation to the dispute resolution board.",
                        "response_deadline": datetime.date(2026, 12, 10),
                    },
                    "citizens": [
                        ("Amit Patel", "MIDC Phase 2", "Site Idle / No Workers", "No workers at the high-tension substation yard for the last month."),
                    ]
                },

                # Project 4: On Track + >25% Fund Mismatch (Financial 75% vs Physical 42% -> Gap 33%)
                {
                    "title": "Central Ward Multi-Specialty Super District Hospital",
                    "project_code": "PRJ-CMS-04",
                    "public_slug": "prj-cms-04-central-district-hospital",
                    "area_zone": "Central Ward",
                    "sector": "Healthcare Infra",
                    "contractor": contractor_map["INF-NUL-2020-78"],
                    "chief_engineer": "Dr. Pradeep Sen",
                    "location_landmark": "Near Civil Secretariat Complex",
                    "sanctioned_budget_cr": Decimal("450.00"),
                    "released_funds_cr": Decimal("360.00"),
                    "spent_funds_cr": Decimal("337.50"),
                    "physical_progress_pct": Decimal("42.00"),
                    "start_date": datetime.date(2025, 8, 1),
                    "target_deadline": datetime.date(2027, 8, 31),
                    "status": "On Track",
                    "daily_penalty_rate_lakhs": Decimal("2.00"),
                    "milestones": [
                        {"order": 1, "title": "Basement Excavation & Seismic Retaining Walls", "progress": 100, "blocked": False, "reason": ""},
                        {"order": 2, "title": "RCC Structural Superstructure (Floors 1-9)", "progress": 70, "blocked": False, "reason": ""},
                        {"order": 3, "title": "HVAC, Medical Gas & Cleanroom Piping", "progress": 40, "blocked": False, "reason": ""},
                        {"order": 4, "title": "Interior Architecture & Modular Operation Theatres", "progress": 0, "blocked": False, "reason": ""},
                        {"order": 5, "title": "Medical Equipment Commissioning & Bio-Safety Certification", "progress": 0, "blocked": False, "reason": ""},
                    ],
                    "tranches": [
                        (1, Decimal("110.00"), Decimal("0.00"), True, "Released", datetime.date(2025, 8, 15)),
                        (2, Decimal("140.00"), Decimal("30.00"), True, "Released", datetime.date(2026, 2, 10)),
                        (3, Decimal("110.00"), Decimal("65.00"), False, "Locked - Audit Hold", None),  # Locked due to mismatch!
                        (4, Decimal("90.00"), Decimal("100.00"), False, "Pending Milestone", None),
                    ],
                    "inspections": [
                        {
                            "inspector_name": "K. V. Ramanathan",
                            "inspection_date": datetime.date(2026, 9, 30),
                            "physical_pct_recorded": Decimal("42.00"),
                            "site_condition_tag": "Procurement Ahead of Schedule",
                            "remarks": "Upfront advance for specialized medical equipment accounts for financial lead. Physical RCC frame at floor 7.",
                        }
                    ],
                    "notice": {
                        "notice_number": "SCN-2026-CMS-04",
                        "violation_type": "Fund Mismatch",
                        "delay_days_cited": 0,
                        "penalty_lakhs": Decimal("0.00"),
                        "official_remarks": "33% financial expenditure lead exceeding physical completion. Contractor instructed to submit equipment escrow guarantee.",
                        "response_deadline": datetime.date(2026, 12, 15),
                    },
                    "citizens": [
                        ("Kavita Sharma", "Civil Lines Extension", "Work Actively Moving", "Tower crane in active operation, floor slab 7 concrete being pumped today."),
                    ]
                },

                # Project 5: On Track (Balanced)
                {
                    "title": "North Zone Urban Metro Feeder Line & Depot",
                    "project_code": "PRJ-NUM-05",
                    "public_slug": "prj-num-05-north-zone-metro-feeder",
                    "area_zone": "North Zone",
                    "sector": "Railways & Metro",
                    "contractor": contractor_map["INF-APX-2021-09"],
                    "chief_engineer": "V. S. Raghavan",
                    "location_landmark": "North Industrial Depot Yard Km 3",
                    "sanctioned_budget_cr": Decimal("580.00"),
                    "released_funds_cr": Decimal("220.00"),
                    "spent_funds_cr": Decimal("190.00"),
                    "physical_progress_pct": Decimal("30.00"),
                    "start_date": datetime.date(2026, 2, 1),
                    "target_deadline": datetime.date(2028, 1, 31),
                    "status": "On Track",
                    "daily_penalty_rate_lakhs": Decimal("2.50"),
                    "milestones": [
                        {"order": 1, "title": "Depot Land Acquisition & Grading", "progress": 100, "blocked": False, "reason": ""},
                        {"order": 2, "title": "Viaduct Pier Construction & Stabling Lines", "progress": 50, "blocked": False, "reason": ""},
                        {"order": 3, "title": "Traction Power 25kV OHE & Signaling Installation", "progress": 0, "blocked": False, "reason": ""},
                        {"order": 4, "title": "Rolling Stock Delivery & Dynamic Testing", "progress": 0, "blocked": False, "reason": ""},
                        {"order": 5, "title": "Safety Commissioner Inspection & Commercial Launch", "progress": 0, "blocked": False, "reason": ""},
                    ],
                    "tranches": [
                        (1, Decimal("150.00"), Decimal("0.00"), True, "Released", datetime.date(2026, 2, 15)),
                        (2, Decimal("150.00"), Decimal("30.00"), True, "Released", datetime.date(2026, 8, 1)),
                        (3, Decimal("150.00"), Decimal("65.00"), False, "Pending Milestone", None),
                        (4, Decimal("130.00"), Decimal("100.00"), False, "Pending Milestone", None),
                    ],
                    "inspections": [
                        {
                            "inspector_name": "B. N. Pandey",
                            "inspection_date": datetime.date(2026, 8, 25),
                            "physical_pct_recorded": Decimal("30.00"),
                            "site_condition_tag": "Satisfactory Progress",
                            "remarks": "Pier cap construction progressing in synchronization with casting yard schedule.",
                        }
                    ],
                    "notice": None,
                    "citizens": [
                        ("Priya Sundaram", "Depot Road", "Work Actively Moving", "Foundations and pier casting works moving briskly with night shifts."),
                    ]
                },

                # Project 6: Completed
                {
                    "title": "Central Ward Smart Drainage & Stormwater Trunk Interceptor",
                    "project_code": "PRJ-CSD-06",
                    "public_slug": "prj-csd-06-central-smart-drainage",
                    "area_zone": "Central Ward",
                    "sector": "Water Supply",
                    "contractor": contractor_map["INF-LNB-2019-44"],
                    "chief_engineer": "Anita Roy",
                    "location_landmark": "Old City Main Outfall Outflow",
                    "sanctioned_budget_cr": Decimal("95.00"),
                    "released_funds_cr": Decimal("95.00"),
                    "spent_funds_cr": Decimal("92.50"),
                    "physical_progress_pct": Decimal("100.00"),
                    "start_date": datetime.date(2025, 1, 1),
                    "target_deadline": datetime.date(2026, 8, 31),
                    "status": "Completed",
                    "daily_penalty_rate_lakhs": Decimal("0.40"),
                    "milestones": [
                        {"order": 1, "title": "Hydraulic Capacity Modeling & Trenching", "progress": 100, "blocked": False, "reason": ""},
                        {"order": 2, "title": "Precast Box Culvert Laying (12 Km)", "progress": 100, "blocked": False, "reason": ""},
                        {"order": 3, "title": "Smart Sluice Gates & Silt Trap Chambers", "progress": 100, "blocked": False, "reason": ""},
                        {"order": 4, "title": "Automated Rain-Gauge & Outfall Sensor Network", "progress": 100, "blocked": False, "reason": ""},
                        {"order": 5, "title": "Monsoon Stress Testing & Final Municipal Handover", "progress": 100, "blocked": False, "reason": ""},
                    ],
                    "tranches": [
                        (1, Decimal("25.00"), Decimal("0.00"), True, "Released", datetime.date(2025, 1, 15)),
                        (2, Decimal("30.00"), Decimal("30.00"), True, "Released", datetime.date(2025, 6, 1)),
                        (3, Decimal("25.00"), Decimal("65.00"), True, "Released", datetime.date(2025, 11, 20)),
                        (4, Decimal("15.00"), Decimal("100.00"), True, "Released", datetime.date(2026, 8, 25)),
                    ],
                    "inspections": [
                        {
                            "inspector_name": "Dr. Pradeep Sen",
                            "inspection_date": datetime.date(2026, 8, 28),
                            "physical_pct_recorded": Decimal("100.00"),
                            "site_condition_tag": "Project Commissioned",
                            "remarks": "Final audit passed. Zero waterlogging observed during torrential trial runs.",
                        }
                    ],
                    "notice": None,
                    "citizens": [
                        ("Deepak Verma", "Old City Bazaar", "Work Actively Moving", "Drainage trunk line is fully complete. No waterlogging this monsoon."),
                    ]
                },
            ]

            self.stdout.write("Creating projects, milestones, subtasks, tranches, simulations, and notices...")
            for p_dict in projects_data:
                milestones_info = p_dict.pop("milestones")
                tranches_info = p_dict.pop("tranches")
                inspections_info = p_dict.pop("inspections")
                notice_info = p_dict.pop("notice")
                citizens_info = p_dict.pop("citizens")

                project = AreaProject.objects.create(**p_dict)

                # 3. Create 5 Milestones with subtasks
                for m_info in milestones_info:
                    stage = MilestoneStage.objects.create(
                        project=project,
                        stage_order=m_info["order"],
                        title=m_info["title"],
                        progress_pct=Decimal(str(m_info["progress"])),
                        is_blocked=m_info["blocked"],
                        blocker_reason=m_info["reason"],
                    )

                    prog = m_info["progress"]
                    if prog >= 100:
                        subtask_specs = [
                            ("Initial engineering validation", 10, True),
                            ("Execution & installation", 25, True),
                            ("Quality sign-off & signpost", 15, True),
                        ]
                    elif prog >= 60:
                        subtask_specs = [
                            ("Initial engineering validation", 12, True),
                            ("Execution & installation", 30, True),
                            ("Quality sign-off & signpost", 20, False),
                        ]
                    elif prog >= 30:
                        subtask_specs = [
                            ("Initial engineering validation", 14, True),
                            ("Execution & installation", 28, False),
                            ("Quality sign-off & signpost", 18, False),
                        ]
                    else:
                        subtask_specs = [
                            ("Initial engineering validation", 15, False),
                            ("Execution & installation", 30, False),
                            ("Quality sign-off & signpost", 20, False),
                        ]

                    for title, est_days, done in subtask_specs:
                        SubTask.objects.create(
                            milestone=stage,
                            title=f"{m_info['title']} - {title}",
                            estimated_days=est_days,
                            is_completed=done,
                        )

                # 4. Create 4 FundTrancheRelease records per project
                for t_num, t_amt, t_req_pct, t_rel, t_status, t_date in tranches_info:
                    FundTrancheRelease.objects.create(
                        project=project,
                        tranche_number=t_num,
                        amount_cr=t_amt,
                        required_physical_pct=t_req_pct,
                        is_released=t_rel,
                        release_status=t_status,
                        released_on=t_date,
                    )

                # 5. Create InspectionLogs
                for ins in inspections_info:
                    InspectionLog.objects.create(
                        project=project,
                        inspector_name=ins["inspector_name"],
                        inspection_date=ins["inspection_date"],
                        physical_pct_recorded=ins["physical_pct_recorded"],
                        site_condition_tag=ins["site_condition_tag"],
                        remarks=ins["remarks"],
                    )

                # 6. Create SimulationScenarios
                SimulationScenario.objects.create(
                    project=project,
                    scenario_name="Monsoon Halt Stress Test",
                    weather_days=30,
                    land_months=Decimal("0.0"),
                    material_inflation_pct=Decimal("5.00"),
                    shift_multiplier=Decimal("1.0"),
                    simulated_delay_days=30,
                    revised_budget_cr=project.sanctioned_budget_cr + Decimal("4.50"),
                )
                SimulationScenario.objects.create(
                    project=project,
                    scenario_name="Extended Shift Fast Track",
                    weather_days=15,
                    land_months=Decimal("1.0"),
                    material_inflation_pct=Decimal("0.00"),
                    shift_multiplier=Decimal("1.5"),
                    simulated_delay_days=30,
                    revised_budget_cr=project.sanctioned_budget_cr + Decimal("2.80"),
                )

                # 7. Create ShowCauseNotices if any
                if notice_info:
                    ShowCauseNotice.objects.create(
                        notice_number=notice_info["notice_number"],
                        project=project,
                        contractor=project.contractor,
                        violation_type=notice_info["violation_type"],
                        delay_days_cited=notice_info["delay_days_cited"],
                        penalty_lakhs=notice_info["penalty_lakhs"],
                        official_remarks=notice_info["official_remarks"],
                        response_deadline=notice_info["response_deadline"],
                    )

                # 8. Create CitizenVerifications
                for c_name, c_loc, c_status, c_comment in citizens_info:
                    CitizenVerification.objects.create(
                        project=project,
                        citizen_name=c_name,
                        locality=c_loc,
                        observation_status=c_status,
                        comment=c_comment,
                    )

            # ------------------------------------------------------------------
            # 9. Seed Official Planned Audit & Notice Orders
            # ------------------------------------------------------------------
            self.stdout.write("Creating planned audits and notice orders...")
            wis_proj = AreaProject.objects.filter(project_code="PRJ-WIS-03").first()
            if wis_proj:
                PlannedAudit.objects.create(
                    notice_code="AUD-2026-PRJ-WIS-03-88214",
                    project=wis_proj,
                    audit_type="Quality & Materials Compliance",
                    scheduled_date=datetime.date(2026, 11, 20),
                    scheduled_time=datetime.time(10, 30),
                    lead_auditor="Er. V. R. Deshmukh",
                    auditor_designation="Superintending Engineer (Quality Assurance)",
                    mandatory_attendees="Contractor Project Director, ROW Liaison Officer, Substation Technical Lead",
                    required_documents="Measurement Book (MB), Aviation Radar Buffer Clearance Certificates, High-Voltage Tower Footing Concrete Cube Slips",
                    special_instructions="Mandatory core sampling of foundation footing at Grid Pier 4; review high-voltage clearance corridors.",
                    status="Notice Dispatched",
                    dispatched_at=timezone.make_aware(datetime.datetime(2026, 11, 14, 11, 0)),
                )

            cms_proj = AreaProject.objects.filter(project_code="PRJ-CMS-04").first()
            if cms_proj:
                PlannedAudit.objects.create(
                    notice_code="AUD-2026-PRJ-CMS-04-19402",
                    project=cms_proj,
                    audit_type="Financial Discrepancy Forensic Audit",
                    scheduled_date=datetime.date(2026, 11, 22),
                    scheduled_time=datetime.time(11, 0),
                    lead_auditor="Er. Anita Kulkarni",
                    auditor_designation="Chief Vigilance & Expenditure Auditor",
                    mandatory_attendees="Finance Controller, Chief Structural Engineer, Navodaya LifeLines Project Director",
                    required_documents="Sub-contractor Invoice Vouchers, Steel & Cement Procurement Waybills, Daily Labor Muster Rolls, Stage 2 Raft Measurement Sheets",
                    special_instructions="Physical-to-financial verification required due to +33% spend lead prior to Stage 3 tranche release approval.",
                    status="Scheduled",
                )

            ece_proj = AreaProject.objects.filter(project_code="PRJ-ECE-01").first()
            if ece_proj:
                PlannedAudit.objects.create(
                    notice_code="AUD-2026-PRJ-ECE-01-44109",
                    project=ece_proj,
                    audit_type="Statutory Milestone Verification",
                    scheduled_date=datetime.date(2026, 11, 25),
                    scheduled_time=datetime.time(9, 30),
                    lead_auditor="Er. P. K. Srivastava",
                    auditor_designation="Superintending Engineer (Roads & Bridges)",
                    mandatory_attendees="Resident Site Engineer, Bitumen Batching Plant In-Charge, Apex Infra Safety Director",
                    required_documents="Asphalt Core Extraction Test Results, Girder Deflection Slips, Traffic Diversion Sanction Order",
                    special_instructions="Evaluate 61-day schedule delay recovery; inspect double-shift labor deployment on Km 14.5 pier cap.",
                    status="Notice Dispatched",
                    dispatched_at=timezone.make_aware(datetime.datetime(2026, 11, 12, 16, 30)),
                )

        self.stdout.write(self.style.SUCCESS("Successfully seeded 4 contractors, 6 projects, 30 milestones, 90 subtasks, 24 fund tranches, 12 simulation scenarios, planned audits, and citizen verifications."))
