from app.engines.module_engine import ModuleEngine
from app.engines.pricing_engine import PricingEngine


class _ChattyLLM:
    def __init__(self, payload):
        self.payload = payload

    def generate_json(self, prompt, **kwargs):
        return dict(self.payload)


class TestDynamicModuleEngine:
    def test_lean_hospitality_scopes_to_mvp_and_splits_optional(self):
        engine = ModuleEngine()
        res = engine.run({
            "domain": "hospitality",
            "project_type": "web_app",
            "description": "Food restaurant website with menu, online ordering, table reservations, contact and map.",
            "budget_amount": 300_000,
            "budget_currency": "INR",
            "target_duration_weeks": 8,
            "project_scale": "lean",
        })
        assert res["module_count"] == 4
        assert res["advanced_modules"] == []
        assert len(res["optional_modules"]) >= 2
        names = [m["name"] for m in res["modules"]]
        assert any("Menu" in n for n in names)
        assert any("Ordering" in n for n in names)
        assert any("Reservation" in n for n in names)

    def test_lean_llm_output_is_capped_to_4_mvp_modules(self):
        llm_payload = {
            "core_modules": [
                {"name": f"Module {i}", "description": f"Detailed module {i} handling core restaurant workflow."}
                for i in range(1, 8)
            ],
            "advanced_modules": [
                {"name": "Analytics Dashboard", "description": "Sales heatmaps and executive reporting exports."},
                {"name": "Loyalty Engine", "description": "Customer rewards and voucher redemption."},
            ],
        }
        engine = ModuleEngine(_ChattyLLM(llm_payload))
        res = engine.run({
            "domain": "hospitality",
            "description": "Restaurant website with 3 lakhs budget and 2 months timeline.",
            "budget_amount": 300_000,
            "budget_currency": "INR",
            "target_duration_weeks": 8,
            "project_scale": "lean",
        })
        assert res["module_count"] == 4
        assert len(res["optional_modules"]) >= 3

    def test_custom_domain_detects_restaurant_keywords_without_llm(self):
        engine = ModuleEngine()
        res = engine.run({
            "domain": "custom",
            "description": "Food restaurant website for online table reservation and menu ordering.",
            "budget_amount": 300_000,
            "project_scale": "lean",
        })
        names = [m["name"] for m in res["modules"]]
        assert any("Menu" in n for n in names)


class TestDynamicPricingEngine:
    def test_3_lakh_restaurant_budget_reconciles_exact_with_no_enterprise_floor(self):
        engine = PricingEngine()
        modules = [
            {"name": "Menu & Catalog Management"},
            {"name": "Online Ordering & Checkout"},
            {"name": "Table Reservation Scheduler"},
            {"name": "Responsive UI, Contact & Map"},
        ]
        res = engine.run({
            "currency": "INR",
            "budget_amount": 300_000,
            "budget_range": "low",
            "project_scale": "lean",
            "module_data": {"modules": modules, "optional_modules": [{"name": "Analytics Dashboard"}]},
            "feature_data": {"recommended_features": [{"name": "Analytics"}]},
            "industry_data": {"complexity": "medium"},
        })
        assert res["pricing_tier"] == "basic"
        assert res["one_time_cost"] == 300_000
        assert res["budget_fit_status"] == "fitted_to_budget"
        assert res["monthly_cost"] <= 10_000
        assert res["optional_phase2_modules"] == ["Analytics Dashboard"]

        breakdown = res["effort_breakdown"]
        for row in breakdown.values():
            assert row["cost"] == row["hours"] * row["hourly_rate"]
        assert sum(r["cost"] for r in breakdown.values()) + res["platform_setup_cost"] == res["one_time_cost"]
        assert res["total_effort_hours"] == sum(r["hours"] for r in breakdown.values())

    def test_lean_default_without_stated_budget_stays_affordable(self):
        engine = PricingEngine()
        res = engine.run({
            "currency": "INR",
            "project_scale": "lean",
            "module_data": {"modules": [{"name": f"Core {i}"} for i in range(4)]},
            "industry_data": {"complexity": "medium"},
        })
        assert res["pricing_tier"] == "basic"
        assert res["one_time_cost"] < 400_000
        assert res["monthly_cost"] < 15_000

    def test_enterprise_rfb_respects_budget_cap_without_padding(self):
        engine = PricingEngine()
        res = engine.run({
            "currency": "INR",
            "budget_amount": 24_000_000,
            "project_scale": "enterprise",
            "module_data": {"modules": [{"name": f"MOD-{i}"} for i in range(7)]},
            "industry_data": {"complexity": "high"},
        })
        assert res["pricing_tier"] == "enterprise"
        assert res["one_time_cost"] < 24_000_000
        assert res["budget_fit_status"] == "within_budget"

    def test_usd_budget_fits_exact(self):
        engine = PricingEngine()
        res = engine.run({
            "currency": "USD",
            "budget_amount": 8_000,
            "project_scale": "lean",
            "module_data": {"modules": [{"name": "Menu"}, {"name": "Ordering"}, {"name": "Booking"}]},
            "industry_data": {"complexity": "medium"},
        })
        assert res["currency"] == "USD"
        assert res["pricing_tier"] == "basic"
        assert res["one_time_cost"] == 8_000
        breakdown = res["effort_breakdown"]
        assert sum(r["cost"] for r in breakdown.values()) + res["platform_setup_cost"] == 8_000
