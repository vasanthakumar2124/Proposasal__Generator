from app.engines.tech_stack_engine import TechStackEngine


class FakeLLM:
    def __init__(self, result=None):
        self.result = result or {"rationale": "React 19 matches the marketplace UI needs while FastAPI serves the API reliably."}
        self.calls = []

    def generate_json(self, prompt, complexity="simple", max_tokens=1024):
        self.calls.append(prompt)
        return self.result


class TestTechStackEngine:
    def setup_method(self):
        self.engine = TechStackEngine()

    def test_default_web_app(self):
        result = self.engine.run({"description": "Build a website"})
        assert "React 19" in {i["name"] for i in result["technology_stack"]["frontend"]}
        assert result["rationale"]

    def test_saas_platform_alias_resolves_to_saas(self):
        result = self.engine.run({"project_type": "saas_platform", "description": "Multi-tenant SaaS"})
        assert "Stripe" in {i["name"] for i in result["technology_stack"]["backend"]}

    def test_ecommerce_template(self):
        result = self.engine.run({"project_type": "ecommerce", "description": "Online store"})
        assert "Stripe" in {i["name"] for i in result["technology_stack"]["backend"]}
        assert "Elasticsearch" in {i["name"] for i in result["technology_stack"]["database"]}

    def test_mobile_template(self):
        result = self.engine.run({"project_type": "mobile_app", "description": "Mobile app"})
        assert "React Native" in {i["name"] for i in result["technology_stack"]["frontend"]}

    def test_unknown_type_falls_back_to_web_app(self):
        result = self.engine.run({"project_type": "quantum", "description": "x"})
        assert "React 19" in {i["name"] for i in result["technology_stack"]["frontend"]}

    def test_llm_rationale_used_when_present(self):
        engine = TechStackEngine(llm=FakeLLM())
        result = engine.run({
            "project_type": "ecommerce",
            "domain": "retail",
            "description": "An online store with product search and Stripe checkout.",
        })
        assert "React 19" in result["rationale"]

    def test_llm_failure_falls_back_to_deterministic_rationale(self):
        class BoomLLM(FakeLLM):
            def generate_json(self, *a, **k):
                raise RuntimeError("quota")

        engine = TechStackEngine(llm=BoomLLM())
        result = engine.run({"project_type": "web_app", "description": "A website"})
        assert result["rationale"]
        assert "React" in result["rationale"] or "stack" in result["rationale"]

    def test_no_description_skips_llm(self):
        class TrackLLM(FakeLLM):
            pass

        engine = TechStackEngine(llm=TrackLLM())
        result = engine.run({"project_type": "web_app", "description": ""})
        assert result["rationale"]
        assert engine.llm.calls == []

    def test_standard_web_app_excludes_unsolicited_ai_boilerplate(self):
        result = self.engine.run({"project_type": "web_app", "description": "Corporate client portal with forms"})
        names = {i["name"] for i in result["full_stack"]}
        assert "PostgreSQL" in names
        assert "LangGraph" not in names
        assert "Qdrant" not in names
        assert "Sentence Transformers" not in names
        assert "ai_ml" not in result["technology_stack"]

    def test_traffic_monitoring_overlay_selects_realtime_and_vision(self):
        result = self.engine.run({
            "project_type": "web_app",
            "domain": "government",
            "description": "Live city traffic monitoring with CCTV ANPR cameras, GPS corridor sensors, and real-time dashboards.",
        })
        names = {i["name"] for i in result["full_stack"]}
        assert "WebSockets / MQTT Broker" in names
        assert "TimescaleDB / PostGIS" in names
        assert "Leaflet / Mapbox GL" in names
        assert "OpenCV / ONNX Vision" in names
        assert "LangGraph" not in names
        assert "Event-Driven" in result["architecture_pattern"]

    def test_genai_rag_signals_include_llm_and_qdrant(self):
        result = self.engine.run({
            "project_type": "web_app",
            "description": "Enterprise RAG knowledge assistant with LLM semantic search over PDFs.",
        })
        names = {i["name"] for i in result["full_stack"]}
        assert "Gemini / OpenAI / Groq" in names
        assert "Qdrant" in names

    def test_rfp_mandated_polyglot_java_postgis_onprem_and_map_apis(self):
        result = self.engine.run({
            "project_type": "web_app",
            "domain": "government",
            "description": (
                "Tamil Nadu Police live traffic monitoring tender on State Data Centre / NIC MeghRaj. "
                "Requires Java (Spring Boot) transactional core API, Python analytics workers, Angular UI, "
                "PostgreSQL + PostGIS road segments, Google Maps / Mappls adaptive polling, and patrol responder Android app."
            ),
        })
        backend_names = {i["name"] for i in result["technology_stack"]["backend"]}
        frontend_names = {i["name"] for i in result["technology_stack"]["frontend"]}
        db_names = {i["name"] for i in result["technology_stack"]["database"]}
        cloud_names = {i["name"] for i in result["technology_stack"]["cloud"]}

        assert "Java (Spring Boot)" in backend_names
        assert "Python 3.12+" in backend_names
        assert "Angular" in frontend_names
        assert "React 19" not in frontend_names
        assert "PostgreSQL + PostGIS" in db_names
        assert "mobile" in result["technology_stack"]
        assert "integrations" in result["technology_stack"]
        assert "NIC MeghRaj / State Data Centre / On-Premise" in cloud_names
        assert "Cloudflare" not in cloud_names
        assert result["alignment"]["cloud"]
        assert result["alignment"]["integrations"]

    def test_rfp_java_only_replaces_unrequested_fastapi_and_renders_alignment(self):
        from app.export.renderers.html_renderer import html_pdf_renderer

        result = self.engine.run({
            "project_type": "web_app",
            "description": "Enterprise banking portal built using Java Spring Boot and Angular with MySQL.",
        })
        backend_names = {i["name"] for i in result["technology_stack"]["backend"]}
        assert "Java (Spring Boot)" in backend_names
        assert "FastAPI" not in backend_names
        assert "MySQL / MariaDB" in {i["name"] for i in result["technology_stack"]["database"]}

        html = html_pdf_renderer.render_html({
            "title": "Banking Portal",
            "metadata": {"proposal_title": "Banking Portal", "currency": "INR"},
            "technology_stack": {
                **{
                    layer: [it["name"] for it in items]
                    for layer, items in result["technology_stack"].items()
                },
                "alignment": result["alignment"],
                "rationale": result["rationale"],
            },
        })
        assert "RFP Alignment" in html
        assert "Java (Spring Boot)" in html
