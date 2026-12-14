from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field


class CompanyProfileCreateRequest(BaseModel):
    company_name: str = Field("", max_length=200)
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


class CompanyProfileUpdateRequest(BaseModel):
    company_name: Optional[str] = Field(None, max_length=200)
    tagline: Optional[str] = None
    website: Optional[str] = None
    industry: Optional[str] = None
    founded_year: Optional[int] = None
    company_size: Optional[str] = None
    headquarters: Optional[str] = None
    offices: Optional[list[str]] = None
    description: Optional[str] = None
    services: Optional[list[str]] = None
    specializations: Optional[list[str]] = None
    technologies: Optional[list[str]] = None
    certifications: Optional[list[str]] = None
    awards: Optional[list[str]] = None
    key_clients: Optional[list[str]] = None
    case_studies: Optional[list[str]] = None
    industries_served: Optional[list[str]] = None
    project_count: Optional[int] = None
    years_experience: Optional[int] = None
    team_size: Optional[int] = None
    key_team_members: Optional[list[dict]] = None
    hiring: Optional[bool] = None
    payment_terms: Optional[str] = None
    billing_model: Optional[str] = None
    hourly_rates: Optional[dict] = None
    minimum_project_size: Optional[str] = None
    sla_terms: Optional[str] = None
    support_hours: Optional[str] = None
    support_contact: Optional[str] = None
    maintenance_included: Optional[bool] = None
    warranty_period: Optional[str] = None
    legal_entity_name: Optional[str] = None
    registration_number: Optional[str] = None
    tax_id: Optional[str] = None
    insurance_coverage: Optional[str] = None
    nda_available: Optional[bool] = None
    terms_and_conditions_url: Optional[str] = None
    logo_url: Optional[str] = None
    brand_colors: Optional[dict] = None
    proposal_footer: Optional[str] = None
    proposal_disclaimer: Optional[str] = None
    custom_fields: Optional[dict] = None


class CompanyProfileResponse(BaseModel):
    id: str = Field(alias="_id")
    organization_id: str
    created_by: str
    company_name: str
    tagline: str
    website: str
    industry: str
    founded_year: Optional[int]
    company_size: str
    headquarters: str
    offices: list[str]
    description: str
    services: list[str]
    specializations: list[str]
    technologies: list[str]
    certifications: list[str]
    awards: list[str]
    key_clients: list[str]
    case_studies: list[str]
    industries_served: list[str]
    project_count: Optional[int]
    years_experience: Optional[int]
    team_size: Optional[int]
    key_team_members: list[dict]
    hiring: bool
    payment_terms: str
    billing_model: str
    hourly_rates: dict
    minimum_project_size: str
    sla_terms: str
    support_hours: str
    support_contact: str
    maintenance_included: bool
    warranty_period: str
    legal_entity_name: str
    registration_number: str
    tax_id: str
    insurance_coverage: str
    nda_available: bool
    terms_and_conditions_url: str
    logo_url: str
    brand_colors: dict
    proposal_footer: str
    proposal_disclaimer: str
    custom_fields: dict
    status: str
    created_at: datetime
    updated_at: datetime

    model_config = {"populate_by_name": True, "from_attributes": True}
