from datetime import timedelta
from decimal import Decimal
from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from django.utils import timezone

from builder.models import BuilderProfile, DailyProgressReport, NoticeResponse
from governance.models import Contractor, ShowCauseNotice
from monitor.models import AreaProject, MilestoneStage


class Command(BaseCommand):
    help = "Seeds builder accounts, profiles, and initial End-of-Day (EOD) Daily Progress Reports."

    def handle(self, *args, **options):
        self.stdout.write(self.style.NOTICE("Initializing Builder Portal accounts and EOD reports..."))

        contractors = {
            'builder_apex': ('Apex Infra Engineering Ltd', 'Chief Project Engineer', '9876543210', 'APX-SITE-01'),
            'builder_larsen': ('Larsen & Buildwell Pvt Ltd', 'Vice President - Civil Projects', '9876543211', 'LNB-SITE-04'),
            'builder_vanguard': ('Vanguard Civic Projects', 'Lead Utilities Director', '9876543212', 'VCP-SITE-09'),
            'builder_navodaya': ('Navodaya Urban Lifelines', 'Senior Hospital Architect', '9876543213', 'NUL-SITE-02'),
        }

        user_map = {}
        for username, (c_name, desig, phone, badge) in contractors.items():
            contractor = Contractor.objects.filter(name__icontains=c_name.split()[0]).first()
            if not contractor:
                self.stdout.write(self.style.WARNING(f"Contractor {c_name} not found in database. Skipping."))
                continue

            user, created = User.objects.get_or_create(username=username)
            user.set_password("Builder@123")
            user.first_name = c_name.split()[0]
            user.last_name = "Site Lead"
            user.email = f"{username}@infra.gov.in"
            user.save()

            profile, p_created = BuilderProfile.objects.get_or_create(
                user=user,
                defaults={
                    'contractor': contractor,
                    'designation': desig,
                    'phone': phone,
                    'badge_number': badge
                }
            )
            if not p_created:
                profile.contractor = contractor
                profile.designation = desig
                profile.save()

            user_map[username] = (user, contractor)
            self.stdout.write(self.style.SUCCESS(f"User [{username}] configured -> {contractor.name}"))

        # Seed sample EOD Daily Progress Reports
        today = timezone.now().date()
        yesterday = today - timedelta(days=1)
        two_days_ago = today - timedelta(days=2)

        dpr_samples = [
            # Apex Infra Project
            {
                'username': 'builder_apex',
                'report_date': today,
                'progress_increment_pct': Decimal('0.35'),
                'skilled_workers': 22,
                'unskilled_workers': 45,
                'machinery_deployed': '2 Batching Plants, 1 Mobile Crane, 4 Concrete Mixers, 3 Tippers',
                'work_summary': 'Completed casting of Pier Cap #14 and #15 along Section B. Erected 3 precast box girders using mobile hydraulic cranes. Reinforcement rebar tying completed for pier stem #16.',
                'roadblocks_encountered': 'Minor traffic clearance slowdown during daytime transport of 28m girder segments. Diverted delivery to night shift.',
                'verification_status': 'Verified by Engineer',
                'engineer_notes': 'Workmanship and slump test results compliant with IRC:112-2020 standards.',
            },
            {
                'username': 'builder_apex',
                'report_date': yesterday,
                'progress_increment_pct': Decimal('0.40'),
                'skilled_workers': 20,
                'unskilled_workers': 40,
                'machinery_deployed': '1 Piling Rig, 3 Mixers, 2 Tippers',
                'work_summary': 'Drilling and bentonite slurry circulation completed for foundation piles #42 and #43. Rebar cages lowered and concrete pour completed with tremie pipe.',
                'roadblocks_encountered': 'Intermittent evening showers delayed concrete transit by 45 minutes.',
                'verification_status': 'Verified by Engineer',
                'engineer_notes': 'Pile integrity test scheduled for next week.',
            },
            # Larsen & Buildwell Project
            {
                'username': 'builder_larsen',
                'report_date': today,
                'progress_increment_pct': Decimal('0.25'),
                'skilled_workers': 18,
                'unskilled_workers': 30,
                'machinery_deployed': '1 Heavy Duty Trenching Excavator, 1 Cable Puller, 2 DG Sets',
                'work_summary': 'Excavated 140 linear meters of underground high-voltage transmission trench along Sector 4 corridor. Laid RCC cable protection tiles and sand bedding.',
                'roadblocks_encountered': 'Discovered an unmapped telecom optical fiber conduit at Chainage 2+140. Paused pneumatic trenching to prevent severance.',
                'verification_status': 'Submitted',
                'engineer_notes': '',
            },
            # Vanguard Civic Project (Water Project)
            {
                'username': 'builder_vanguard',
                'report_date': yesterday,
                'progress_increment_pct': Decimal('0.20'),
                'skilled_workers': 14,
                'unskilled_workers': 25,
                'machinery_deployed': '1 Deep Well Boring Rig, 2 Dewatering Slurry Pumps',
                'work_summary': 'Advanced pilot bore for Deep Aquifer Intake Well #3 to depth of 78 meters. Maintained hydrostatic pressure with mud circulation.',
                'roadblocks_encountered': 'Hard subterranean basalt strata encountered between 62m and 74m depth. Slowed drilling penetration rate.',
                'verification_status': 'Submitted',
                'engineer_notes': '',
            },
            # Navodaya Urban Lifelines (Hospital Project)
            {
                'username': 'builder_navodaya',
                'report_date': two_days_ago,
                'progress_increment_pct': Decimal('0.30'),
                'skilled_workers': 25,
                'unskilled_workers': 35,
                'machinery_deployed': '1 Tower Crane, 2 Transit Mixers, 1 High-Pressure Concrete Pump',
                'work_summary': 'Cast second floor structural slab for Emergency Medical Wing Block B. Pumped 180 cubic meters of M35 grade ready-mix concrete.',
                'roadblocks_encountered': 'Concrete pump line choke occurred on third pour; cleared within 25 minutes.',
                'verification_status': 'Verified by Engineer',
                'engineer_notes': 'Concrete cube samples taken for 7-day and 28-day compressive strength testing.',
            },
        ]

        for s in dpr_samples:
            uname = s.pop('username')
            if uname not in user_map:
                continue

            user, contractor = user_map[uname]
            project = AreaProject.objects.filter(contractor=contractor).first()
            if not project:
                continue

            stage = project.milestones.filter(progress_pct__lt=100).first() or project.milestones.first()

            # Prevent duplicate seeding
            exists = DailyProgressReport.objects.filter(
                project=project,
                report_date=s['report_date']
            ).exists()

            if not exists:
                DailyProgressReport.objects.create(
                    project=project,
                    contractor=contractor,
                    submitted_by=user,
                    milestone_stage=stage,
                    **s
                )
                self.stdout.write(self.style.SUCCESS(f"Created DPR for {project.project_code} ({s['report_date']})"))

        # Seed sample response to an active ShowCauseNotice
        notice = ShowCauseNotice.objects.filter(contractor__isnull=False).first()
        if notice and not notice.builder_responses.exists():
            NoticeResponse.objects.create(
                notice=notice,
                contractor=notice.contractor,
                formal_explanation=(
                    f"In response to Docket {notice.notice_number}, we respectfully submit that the cited {notice.delay_days_cited} "
                    f"days schedule variance arose strictly due to unseasonal monsoon inundation and pending statutory right-of-way "
                    f"clearances beyond contractor control. The foundation alignment was submerged for 22 consecutive working days."
                ),
                corrective_action_plan=(
                    "To recover the critical path, we have mobilized a 2.0x Double Shift starting this week, deployed an additional "
                    "mobile hydraulic crane, and increased precast girder curing yard shifts to deliver 4 segments per week."
                )
            )
            self.stdout.write(self.style.SUCCESS(f"Seeded formal NoticeResponse for notice {notice.notice_number}"))

        self.stdout.write(self.style.SUCCESS("All Builder Portal data seeded successfully!"))
