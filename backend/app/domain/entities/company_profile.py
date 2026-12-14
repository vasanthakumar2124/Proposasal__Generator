from datetime import datetime, timezone
from typing import Optional
from pydantic import BaseModel, Field, field_validator


class CompanyProfile(BaseModel):
    id: Optional[str] = Field(default=None, alias="_id")

    @field_validator("id", mode="before")
    @classmethod
    def coerce_id(cls, v):
        return str(v) if v is not None else v

    organization_id: str
    created_by: str = ""
    company_name: str = ""
    tagline: str = ""
    website: str = ""
    industry: str = ""
    founded_year: Optional[int] = None
    company_size: str = ""
    headquarters: str = ""
    offices: list[str] = Field(default_factory=list)
    description: str = ""
    services: list[str] = Field(default_factory=list)
    specializations: list[str] = Field(default_factory=list)
    technologies: list[str] = Field(default_factory=list)
    certifications: list[str] = Field(default_factory=list)
    awards: list[str] = Field(default_factory=list)
    key_clients: list[str] = Field(default_factory=list)
    case_studies: list[str] = Field(default_factory=list)
    industries_served: list[str] = Field(default_factory=list)
    project_count: Optional[int] = None
    years_experience: Optional[int] = None
    team_size: Optional[int] = None
    key_team_members: list[dict] = Field(default_factory=list)
    hiring: bool = False
    payment_terms: str = ""
    billing_model: str = ""
    hourly_rates: dict = Field(default_factory=dict)
    minimum_project_size: str = ""
    sla_terms: str = ""
    support_hours: str = ""
    support_contact: str = ""
    maintenance_included: bool = False
    warranty_period: str = ""
    legal_entity_name: str = ""
    registration_number: str = ""
    tax_id: str = ""
    insurance_coverage: str = ""
    nda_available: bool = False
    terms_and_conditions_url: str = ""
    logo_url: str = ""
    brand_colors: dict = Field(default_factory=dict)
    proposal_footer: str = ""
    proposal_disclaimer: str = ""
    custom_fields: dict = Field(default_factory=dict)
    status: str = "active"
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    model_config = {"populate_by_name": True, "arbitrary_types_allowed": True}
