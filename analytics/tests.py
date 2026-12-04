import datetime
import json
from decimal import Decimal
from django.test import TestCase, Client
from django.urls import reverse

from analytics.models import SimulationScenario, FundTrancheRelease
from governance.models import Contractor
from monitor.models import AreaProject


class AnalyticsAppTests(TestCase):
    def setUp(self):
        self.client = Client()

        self.contractor = Contractor.objects.create(
            name="Apex Infra Engineering Ltd",
            registration_id="INF-APX-TEST",
            contact_person="R. Sharma",
            phone="+91 98000 12345",
            email="contact@apexinfra.in",
            reliability_score=90,
            quality_rating=Decimal("4.60"),
            is_blacklisted=False,
        )

        # 1. Project with Fund Mismatch (Financial 80% vs Physical 40% -> Gap 40%)
        self.project_mismatch = AreaProject.objects.create(
            title="South Zone Aquifer Purification",
            project_code="PRJ-ANA-01",
            area_zone="South Zone",
            sector="Water Supply",
            contractor=self.contractor,
            chief_engineer="Er. S. Nair",
            location_landmark="River Intake Basin",
            sanctioned_budget_cr=Decimal("100.00"),
            released_funds_cr=Decimal("50.00"),
            spent_funds_cr=Decimal("80.00"),  # 80% financial
            physical_progress_pct=Decimal("40.00"),  # 40% physical -> gap 40% >= 20%
            start_date=datetime.date(2025, 1, 1),
            target_deadline=datetime.date(2026, 12, 31),
            status="On Track",
            daily_penalty_rate_lakhs=Decimal("1.00"),
        )

        # 2. Project without Mismatch (Balanced: Financial 30%, Physical 35%)
        self.project_balanced = AreaProject.objects.create(
            title="North Corridor Transit Line",
            project_code="PRJ-ANA-02",
            area_zone="North Zone",
            sector="Railways & Metro",
            contractor=self.contractor,
            chief_engineer="Er. V. Raghavan",
            location_landmark="Depot Mile 3",
            sanctioned_budget_cr=Decimal("200.00"),
            released_funds_cr=Decimal("60.00"),
            spent_funds_cr=Decimal("60.00"),  # 30% financial
            physical_progress_pct=Decimal("35.00"),  # 35% physical
            start_date=datetime.date(2025, 3, 1),
            target_deadline=datetime.date(2027, 3, 31),
            status="On Track",
            daily_penalty_rate_lakhs=Decimal("1.50"),
        )

        # Tranches for Balanced Project (Tranche 1 released, Tranche 2 pending with required 30%)
        self.tranche1 = FundTrancheRelease.objects.create(
            project=self.project_balanced,
            tranche_number=1,
            amount_cr=Decimal("50.00"),
            required_physical_pct=Decimal("0.00"),
            is_released=True,
            release_status="Released",
            released_on=datetime.date(2025, 3, 15),
        )
        self.tranche2 = FundTrancheRelease.objects.create(
            project=self.project_balanced,
            tranche_number=2,
            amount_cr=Decimal("60.00"),
            required_physical_pct=Decimal("30.00"),
            is_released=False,
            release_status="Pending Milestone",
            released_on=None,
        )
        self.tranche3 = FundTrancheRelease.objects.create(
            project=self.project_balanced,
            tranche_number=3,
            amount_cr=Decimal("50.00"),
            required_physical_pct=Decimal("65.00"),
            is_released=False,
            release_status="Pending Milestone",
            released_on=None,
        )

        # Tranches for Mismatch Project
        self.mismatch_tranche1 = FundTrancheRelease.objects.create(
            project=self.project_mismatch,
            tranche_number=1,
            amount_cr=Decimal("25.00"),
            required_physical_pct=Decimal("0.00"),
            is_released=True,
            release_status="Released",
            released_on=datetime.date(2025, 1, 10),
        )
        self.mismatch_tranche2 = FundTrancheRelease.objects.create(
            project=self.project_mismatch,
            tranche_number=2,
            amount_cr=Decimal("30.00"),
            required_physical_pct=Decimal("30.00"),
            is_released=False,
            release_status="Locked - Audit Hold",
            released_on=None,
        )

    def test_simulator_page_render(self):
        url = reverse('analytics:simulator')
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'analytics/simulator.html')

    def test_api_simulate_calculation(self):
        url = reverse('analytics:api_simulate', kwargs={'project_id': self.project_balanced.id})
        response = self.client.get(url, {
            'weather_days': '20',
            'land_months': '1.5',
            'material_inflation': '5.0',
            'shift_multiplier': '1.5',
        })
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data['success'])
        self.assertGreater(data['net_delay_days'], 0)
        self.assertGreater(data['revised_budget_cr'], float(self.project_balanced.sanctioned_budget_cr))
        self.assertIn('recommendation', data)

    def test_api_save_scenario(self):
        url = reverse('analytics:api_save_scenario', kwargs={'project_id': self.project_balanced.id})
        payload = {
            'scenario_name': 'Monsoon Test A',
            'weather_days': 25,
            'land_months': '1.0',
            'material_inflation': '4.50',
            'shift_multiplier': '1.0',
            'simulated_delay_days': 55,
            'revised_budget_cr': '210.50',
        }
        response = self.client.post(url, data=json.dumps(payload), content_type='application/json')
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data['success'])
        self.assertEqual(data['scenario']['scenario_name'], 'Monsoon Test A')
        self.assertTrue(SimulationScenario.objects.filter(scenario_name='Monsoon Test A').exists())

    def test_fund_auditor_page_render(self):
        url = reverse('analytics:fund_auditor')
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'analytics/fund_auditor.html')

    def test_tranche_release_blocked_by_fund_mismatch(self):
        # Mismatch project has fund mismatch >= 20%. Should be locked!
        url = reverse('analytics:api_release_tranche', kwargs={'tranche_id': self.mismatch_tranche2.id})
        response = self.client.post(url)
        self.assertEqual(response.status_code, 400)
        data = response.json()
        self.assertFalse(data['success'])
        self.assertTrue(data['audit_locked'])
        self.assertIn('PFMS Audit Lock', data['error'])
        self.mismatch_tranche2.refresh_from_db()
        self.assertFalse(self.mismatch_tranche2.is_released)

    def test_tranche_release_blocked_by_sequence(self):
        # Tranche 3 requires Tranche 2 to be released first
        url = reverse('analytics:api_release_tranche', kwargs={'tranche_id': self.tranche3.id})
        response = self.client.post(url)
        self.assertEqual(response.status_code, 400)
        data = response.json()
        self.assertIn('PFMS Sequence Lock', data['error'])

    def test_tranche_release_eligible_success(self):
        # Balanced project has 35% physical progress and no mismatch. Tranche 2 requires 30%. Eligible!
        url = reverse('analytics:api_release_tranche', kwargs={'tranche_id': self.tranche2.id})
        initial_released = self.project_balanced.released_funds_cr

        response = self.client.post(url)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data['success'])

        self.tranche2.refresh_from_db()
        self.assertTrue(self.tranche2.is_released)
        self.assertEqual(self.tranche2.release_status, 'Released')
        self.assertIsNotNone(self.tranche2.released_on)

        self.project_balanced.refresh_from_db()
        self.assertEqual(self.project_balanced.released_funds_cr, initial_released + self.tranche2.amount_cr)

    def test_export_portfolio_csv(self):
        url = reverse('analytics:export_portfolio_csv')
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'text/csv')
        self.assertIn('attachment; filename=', response['Content-Disposition'])
        content = response.content.decode('utf-8')
        self.assertIn('PRJ-ANA-01', content)
        self.assertIn('PRJ-ANA-02', content)
        self.assertIn('Sanctioned Budget (Cr)', content)

    def test_logs_explorer_view(self):
        url = reverse('analytics:logs_explorer')
        # All projects
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'analytics/logs_explorer.html')
        self.assertIn('unified_logs', response.context)
        self.assertIn('counts', response.context)

        # Filtered by project
        res_proj = self.client.get(f"{url}?project={self.project_mismatch.id}&type=tranche")
        self.assertEqual(res_proj.status_code, 200)
        self.assertEqual(res_proj.context['selected_project'], self.project_mismatch)

    def test_export_logs_csv(self):
        url = reverse('analytics:export_logs_csv')
        response = self.client.get(f"{url}?project={self.project_mismatch.id}&type=all")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'text/csv')
        self.assertIn('attachment; filename=', response['Content-Disposition'])
        content = response.content.decode('utf-8')
        self.assertIn('Log Type', content)
        self.assertIn('PRJ-ANA-01', content)

    def test_analytics_dashboard_view(self):
        url = reverse('analytics:dashboard')
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'analytics/dashboard.html')
        self.assertIn('analytics', response.context)
        self.assertIn('projects_json', response.context)
        self.assertIn('sectors_json', response.context)
        self.assertIn('zones_json', response.context)

        # Check KPI data
        analytics = response.context['analytics']
        self.assertEqual(analytics['total_projects'], 2)
        self.assertEqual(analytics['fund_mismatch_count'], 1)
        self.assertGreater(analytics['total_sanctioned_cr'], 0)

    def test_api_portfolio_charts(self):
        url = reverse('analytics:api_portfolio_charts')
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data['success'])
        self.assertIn('data', data)
        self.assertEqual(len(data['data']['projects_data']), 2)
        self.assertEqual(data['data']['projects_data'][0]['code'], 'PRJ-ANA-01')
        self.assertIn('financial_spent_pct', data['data']['projects_data'][0])
        self.assertIn('physical_progress_pct', data['data']['projects_data'][0])

