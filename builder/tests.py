from decimal import Decimal
from django.contrib.auth.models import User
from django.test import TestCase, Client
from django.urls import reverse
from django.utils import timezone

from governance.models import Contractor, ShowCauseNotice
from monitor.models import AreaProject, MilestoneStage
from .models import BuilderProfile, DailyProgressReport, NoticeResponse


class BuilderAppTests(TestCase):
    def setUp(self):
        self.client = Client()

        # Create 2 separate Contractors for tenant isolation testing
        self.contractor_a = Contractor.objects.create(
            name="Alpha Builders Ltd",
            registration_id="REG-ALP-001",
            contact_person="Alice Director",
            phone="9876543201",
            email="alice@alpha.com",
            reliability_score=92,
            quality_rating=Decimal('4.50')
        )
        self.contractor_b = Contractor.objects.create(
            name="Beta Construction Corp",
            registration_id="REG-BET-002",
            contact_person="Bob Manager",
            phone="9876543202",
            email="bob@beta.com",
            reliability_score=85,
            quality_rating=Decimal('4.20')
        )

        # Create Users & Profiles
        self.user_a = User.objects.create_user(
            username="builder_alpha",
            password="Builder@123",
            first_name="Alice"
        )
        self.profile_a = BuilderProfile.objects.create(
            user=self.user_a,
            contractor=self.contractor_a,
            designation="Site Manager"
        )

        self.user_b = User.objects.create_user(
            username="builder_beta",
            password="Builder@123",
            first_name="Bob"
        )
        self.profile_b = BuilderProfile.objects.create(
            user=self.user_b,
            contractor=self.contractor_b,
            designation="Project Lead"
        )

        # Create Projects
        self.project_a = AreaProject.objects.create(
            title="Alpha Metro Feeder",
            project_code="PRJ-ALP-01",
            area_zone="North Zone",
            sector="Railways & Metro",
            contractor=self.contractor_a,
            chief_engineer="Er. Sharma",
            location_landmark="Pier 1 to 20",
            sanctioned_budget_cr=Decimal('100.00'),
            target_deadline=timezone.now().date(),
            start_date=timezone.now().date(),
            status="On Track",
            physical_progress_pct=Decimal('25.00')
        )
        self.stage_a = MilestoneStage.objects.create(
            project=self.project_a,
            title="Piling & Substructure",
            stage_order=1,
            progress_pct=Decimal('50.00')
        )

        self.project_b = AreaProject.objects.create(
            title="Beta Expressway Corridor",
            project_code="PRJ-BET-02",
            area_zone="East Corridor",
            sector="Roads & Bridges",
            contractor=self.contractor_b,
            chief_engineer="Er. Rao",
            location_landmark="Km 10 to 30",
            sanctioned_budget_cr=Decimal('200.00'),
            target_deadline=timezone.now().date(),
            start_date=timezone.now().date(),
            status="Delayed",
            physical_progress_pct=Decimal('15.00')
        )

        # Notice for contractor A
        self.notice_a = ShowCauseNotice.objects.create(
            notice_number="SCN-TEST-ALP-01",
            project=self.project_a,
            contractor=self.contractor_a,
            issued_date=timezone.now().date(),
            delay_days_cited=12,
            penalty_lakhs=Decimal('6.00'),
            violation_type="Delay Overrun",
            official_remarks="Schedule slip in girder erection.",
            response_deadline=timezone.now().date() + timezone.timedelta(days=15)
        )

    def test_builder_login_success(self):
        url = reverse('builder:login')
        response = self.client.post(url, {
            'username': 'builder_alpha',
            'password': 'Builder@123'
        })
        self.assertEqual(response.status_code, 302)
        self.assertIn('/builder/', response.url)

    def test_builder_login_invalid(self):
        url = reverse('builder:login')
        response = self.client.post(url, {
            'username': 'builder_alpha',
            'password': 'WrongPassword!'
        })
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'builder/login.html')

    def test_builder_dashboard_tenant_isolation(self):
        # Log in as Builder Alpha
        self.client.login(username='builder_alpha', password='Builder@123')
        url = reverse('builder:dashboard')
        response = self.client.get(url)

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'builder/dashboard.html')

        # Alpha must see project A, but NEVER project B
        projects_in_context = response.context['projects']
        self.assertIn(self.project_a, projects_in_context)
        self.assertNotIn(self.project_b, projects_in_context)

        # Alpha's contractor details present
        self.assertEqual(response.context['contractor'], self.contractor_a)

    def test_builder_dpr_creation(self):
        self.client.login(username='builder_alpha', password='Builder@123')
        url = reverse('builder:dpr_create')

        # Submit an EOD Daily Progress Report
        post_data = {
            'project': self.project_a.id,
            'milestone_stage': self.stage_a.id,
            'report_date': timezone.now().date().isoformat(),
            'skilled_workers': 15,
            'unskilled_workers': 25,
            'machinery_deployed': '1 Crane, 2 Mixers',
            'progress_increment_pct': '0.50',
            'work_summary': 'Poured 45 cubic meters of concrete for Pier Cap #3.',
            'roadblocks_encountered': 'None',
        }
        response = self.client.post(url, post_data)
        self.assertEqual(response.status_code, 302)

        # Verify DPR saved in DB
        dpr = DailyProgressReport.objects.filter(project=self.project_a).first()
        self.assertIsNotNone(dpr)
        self.assertEqual(dpr.contractor, self.contractor_a)
        self.assertEqual(dpr.submitted_by, self.user_a)
        self.assertEqual(dpr.skilled_workers, 15)
        self.assertEqual(dpr.total_manpower, 40)
        self.assertEqual(dpr.verification_status, 'Submitted')

    def test_builder_notice_response(self):
        self.client.login(username='builder_alpha', password='Builder@123')
        url = reverse('builder:respond_notice', kwargs={'notice_id': self.notice_a.id})

        response = self.client.post(url, {
            'formal_explanation': 'Heavy rainfall stalled access roads.',
            'corrective_action_plan': 'Mobilizing 2.0x Double Shift this week.',
        })
        self.assertEqual(response.status_code, 302)

        # Verify response record
        nr = NoticeResponse.objects.filter(notice=self.notice_a).first()
        self.assertIsNotNone(nr)
        self.assertEqual(nr.contractor, self.contractor_a)
        self.assertIn('Double Shift', nr.corrective_action_plan)

    def test_api_verify_dpr(self):
        # Create a DPR with 2.50% progress increment
        initial_progress = self.project_a.physical_progress_pct
        dpr = DailyProgressReport.objects.create(
            project=self.project_a,
            contractor=self.contractor_a,
            milestone_stage=self.stage_a,
            submitted_by=self.user_a,
            report_date=timezone.now().date(),
            progress_increment_pct=Decimal('2.50'),
            work_summary="Foundation rebar tied.",
            skilled_workers=10,
            unskilled_workers=15
        )

        url = reverse('builder:api_verify_dpr', kwargs={'pk': dpr.id})

        # Engineer marks verified -> dynamic progress increase
        res = self.client.post(url, {'action': 'verify', 'notes': 'Checked on site'})
        self.assertEqual(res.status_code, 200)
        json_data = res.json()
        self.assertTrue(json_data['success'])
        self.assertEqual(json_data['status'], 'Verified by Engineer')
        self.assertEqual(json_data['new_project_progress'], float(initial_progress + Decimal('2.50')))
        self.assertIn('chart_data', json_data)

        dpr.refresh_from_db()
        self.project_a.refresh_from_db()
        self.stage_a.refresh_from_db()
        self.assertEqual(dpr.verification_status, 'Verified by Engineer')
        self.assertEqual(dpr.engineer_notes, 'Checked on site')
        self.assertEqual(self.project_a.physical_progress_pct, initial_progress + Decimal('2.50'))
        self.assertEqual(self.stage_a.progress_pct, Decimal('52.50'))

        # Engineer flags dispute -> rolls back the advance
        res2 = self.client.post(url, {'action': 'dispute', 'notes': 'Pour volume discrepancy'})
        self.assertEqual(res2.status_code, 200)
        dpr.refresh_from_db()
        self.project_a.refresh_from_db()
        self.stage_a.refresh_from_db()
        self.assertEqual(dpr.verification_status, 'Flagged Discrepancy')
        self.assertEqual(self.project_a.physical_progress_pct, initial_progress)
        self.assertEqual(self.stage_a.progress_pct, Decimal('50.00'))

    def test_builder_login_page_no_one_click_demo_buttons(self):
        url = reverse('builder:login')
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        content = response.content.decode('utf-8')
        # Ensure demo accounts card and quick-switch buttons are completely removed
        self.assertNotIn('Quick-Switch Prequalified Builders', content)
        self.assertNotIn('loginAs(', content)
        self.assertNotIn('Back to Main Authority Platform', content)

    def test_builder_access_restriction_middleware(self):
        # Logged-in builder attempts to access main authority routes
        self.client.login(username='builder_alpha', password='Builder@123')

        # Attempt to access root explorer
        res_root = self.client.get('/')
        self.assertEqual(res_root.status_code, 302)
        self.assertIn('/builder/', res_root.url)

        # Attempt to access analytics
        res_analytics = self.client.get('/analytics/')
        self.assertEqual(res_analytics.status_code, 302)
        self.assertIn('/builder/', res_analytics.url)

        # Access to builder dashboard should succeed
        res_builder = self.client.get(reverse('builder:dashboard'))
        self.assertEqual(res_builder.status_code, 200)
