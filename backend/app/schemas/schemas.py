"""Pydantic schemas for Phase 1 API request and response validation."""

from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import UUID
from pydantic import BaseModel, ConfigDict, EmailStr, Field


# ============================================
# AUTH & USER SCHEMAS
# ============================================
class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class RegisterRequest(BaseModel):
    name: str = Field(..., min_length=1)
    email: EmailStr
    password: str = Field(..., min_length=8)


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: Optional[str] = None
    email: str
    is_verified: bool = True
    email_verified: bool = True
    avatar_url: Optional[str] = None
    organization_id: Optional[UUID] = None
    workspace_id: Optional[UUID] = None
    created_at: Optional[datetime] = None


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


# ============================================
# DASHBOARD SCHEMAS
# ============================================
class DashboardSummaryResponse(BaseModel):
    user_first_name: str
    workspace_name: str
    organization_name: str
    total_leads: int = 0
    qualified_leads: int = 0
    active_campaigns: int = 0
    total_campaigns: int = 0
    total_emails_sent: int = 0
    today_emails_sent: int = 0
    total_replies: int = 0
    unread_emails: int = 0
    priority_emails: int = 0
    interested_prospects: int = 0
    meetings_requested: int = 0
    pending_followups: int = 0
    open_opportunities: int = 0
    pipeline_value: float = 0.0
    deliverability_rate: float = 100.0
    reply_rate: float = 0.0
    bounce_rate: float = 0.0
    recent_activities: List[dict] = Field(default_factory=list)
    ai_recommendations: List[dict] = Field(default_factory=list)
    weekly_volume: List[dict] = Field(default_factory=list)
    reply_sentiment: dict = Field(default_factory=dict)


# ============================================
# ORGANIZATION & WORKSPACE SCHEMAS
# ============================================
class MemberRoleEnum(str):
    OWNER = "OWNER"
    ADMIN = "ADMIN"
    MEMBER = "MEMBER"


class OrganizationCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    slug: Optional[str] = None
    logo_url: Optional[str] = None


class OrganizationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    slug: str
    logo_url: Optional[str]
    created_at: datetime


class MemberResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    organization_id: UUID
    role: str
    user: Optional[UserResponse] = None
    created_at: datetime


class WorkspaceCreate(BaseModel):
    organization_id: UUID
    name: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = None


class WorkspaceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID
    name: str
    slug: Optional[str]
    description: Optional[str]
    created_at: datetime


# ============================================
# ONBOARDING SCHEMAS
# ============================================
class OnboardingSubmitRequest(BaseModel):
    # Step 1: User Profile
    full_name: str
    role: str
    # Step 2: Company Info
    company_name: str
    website: Optional[str] = None
    industry: Optional[str] = None
    company_size: Optional[str] = None
    # Step 3: Offering
    offering_name: Optional[str] = None
    offering_description: Optional[str] = None
    value_prop: Optional[str] = None
    # Step 4: Target Market
    target_industries: Optional[str] = None
    target_locations: Optional[str] = None
    target_roles: Optional[str] = None
    # Step 5: Primary Goal
    primary_goal: Optional[str] = "Book Meetings"
    # Step 6: Workspace Name
    workspace_name: str = "Sales Outreach"


class OnboardingResponse(BaseModel):
    organization: OrganizationResponse
    workspace: WorkspaceResponse
    profile_saved: bool


# ============================================
# DASHBOARD SUMMARY SCHEMAS
# ============================================
class DashboardSummaryResponse(BaseModel):
    user_first_name: str
    workspace_name: str
    organization_name: str
    total_leads: int = 0
    total_companies: int = 0
    new_leads: int = 0
    qualified_leads: int = 0
    active_campaigns: int = 0
    total_replies: int = 0
    recent_leads: List["LeadResponse"] = []


# ============================================
# PHASE 2 DOMAIN SCHEMAS — COMPANIES & LEADS
# ============================================

class TagCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    color: Optional[str] = "#8d59ff"


class TagResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    workspace_id: UUID
    name: str
    color: Optional[str]
    created_at: datetime


class CompanyCreate(BaseModel):
    workspace_id: UUID
    name: str = Field(..., min_length=1, max_length=255)
    domain: Optional[str] = None
    website: Optional[str] = None
    industry: Optional[str] = None
    company_size: Optional[str] = None
    employee_count: Optional[int] = None
    country: Optional[str] = None
    state: Optional[str] = None
    city: Optional[str] = None
    location: Optional[str] = None
    description: Optional[str] = None
    linkedin_url: Optional[str] = None
    phone: Optional[str] = None
    logo_url: Optional[str] = None
    status: Optional[str] = "ACTIVE"
    source: Optional[str] = "MANUAL"
    metadata_json: Optional[dict] = Field(default_factory=dict)


class CompanyUpdate(BaseModel):
    name: Optional[str] = None
    domain: Optional[str] = None
    website: Optional[str] = None
    industry: Optional[str] = None
    company_size: Optional[str] = None
    employee_count: Optional[int] = None
    country: Optional[str] = None
    state: Optional[str] = None
    city: Optional[str] = None
    location: Optional[str] = None
    description: Optional[str] = None
    linkedin_url: Optional[str] = None
    phone: Optional[str] = None
    logo_url: Optional[str] = None
    status: Optional[str] = None
    source: Optional[str] = None
    metadata_json: Optional[dict] = None


class CompanyResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    workspace_id: UUID
    name: str
    domain: Optional[str] = None
    website: Optional[str] = None
    industry: Optional[str] = None
    company_size: Optional[str] = None
    employee_count: Optional[int] = None
    country: Optional[str] = None
    state: Optional[str] = None
    city: Optional[str] = None
    location: Optional[str] = None
    size: Optional[str] = None
    description: Optional[str] = None
    linkedin_url: Optional[str] = None
    phone: Optional[str] = None
    logo_url: Optional[str] = None
    status: Optional[str] = "ACTIVE"
    source: Optional[str] = "MANUAL"
    metadata_json: Optional[dict] = None
    leads_count: Optional[int] = 0
    created_at: datetime
    updated_at: datetime


class LeadNoteCreate(BaseModel):
    content: str = Field(..., min_length=1)


class LeadNoteUpdate(BaseModel):
    content: str = Field(..., min_length=1)


class LeadNoteResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    workspace_id: UUID
    lead_id: UUID
    author_user_id: UUID
    author_name: Optional[str] = None
    content: str
    created_at: datetime
    updated_at: datetime


class LeadActivityResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    workspace_id: UUID
    lead_id: UUID
    actor_user_id: Optional[UUID] = None
    actor_name: Optional[str] = None
    type: str
    description: str
    metadata_json: Optional[dict] = None
    created_at: datetime


class LeadCreate(BaseModel):
    workspace_id: UUID
    company_id: Optional[UUID] = None
    quick_company_name: Optional[str] = None
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    full_name: Optional[str] = None
    email: Optional[EmailStr] = None
    email_status: Optional[str] = "UNKNOWN"
    phone: Optional[str] = None
    job_title: Optional[str] = None
    department: Optional[str] = None
    seniority: Optional[str] = None
    linkedin_url: Optional[str] = None
    country: Optional[str] = None
    state: Optional[str] = None
    city: Optional[str] = None
    location: Optional[str] = None
    source: Optional[str] = "MANUAL"
    status: Optional[str] = "NEW"
    tag_ids: Optional[List[UUID]] = Field(default_factory=list)
    metadata_json: Optional[dict] = Field(default_factory=dict)


class LeadUpdate(BaseModel):
    company_id: Optional[UUID] = None
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    full_name: Optional[str] = None
    email: Optional[EmailStr] = None
    email_status: Optional[str] = None
    phone: Optional[str] = None
    job_title: Optional[str] = None
    department: Optional[str] = None
    seniority: Optional[str] = None
    linkedin_url: Optional[str] = None
    country: Optional[str] = None
    state: Optional[str] = None
    city: Optional[str] = None
    location: Optional[str] = None
    source: Optional[str] = None
    status: Optional[str] = None
    notes_summary: Optional[str] = None
    tag_ids: Optional[List[UUID]] = None
    metadata_json: Optional[dict] = None


class LeadResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    workspace_id: UUID
    company_id: Optional[UUID] = None
    company_name: Optional[str] = None
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    full_name: Optional[str] = None
    email: Optional[str] = None
    email_status: str = "UNKNOWN"
    phone: Optional[str] = None
    job_title: Optional[str] = None
    department: Optional[str] = None
    seniority: Optional[str] = None
    linkedin_url: Optional[str] = None
    country: Optional[str] = None
    state: Optional[str] = None
    city: Optional[str] = None
    location: Optional[str] = None
    source: Optional[str] = "MANUAL"
    status: str = "NEW"
    notes_summary: Optional[str] = None
    metadata_json: Optional[dict] = None
    last_contacted_at: Optional[datetime] = None
    tags: List[TagResponse] = Field(default_factory=list)
    company: Optional[CompanyResponse] = None
    created_at: datetime
    updated_at: datetime


class BulkLeadActionRequest(BaseModel):
    workspace_id: UUID
    lead_ids: List[UUID] = Field(..., min_items=1)
    action: str  # 'change_status', 'add_tag', 'remove_tag', 'assign_company', 'archive'
    status: Optional[str] = None
    tag_id: Optional[UUID] = None
    company_id: Optional[UUID] = None


class CSVImportColumnMapping(BaseModel):
    csv_header: str
    app_field: str  # 'first_name', 'last_name', 'full_name', 'email', 'phone', 'job_title', 'company', 'industry', 'country', 'city', 'ignore'


class CSVImportPreviewRequest(BaseModel):
    filename: str
    csv_content: str  # Raw CSV string or base64


class CSVImportPreviewResponse(BaseModel):
    filename: str
    total_rows: int
    headers: List[str]
    sample_rows: List[dict]


class CSVImportExecutionRequest(BaseModel):
    workspace_id: UUID
    filename: str
    csv_content: str
    mappings: List[CSVImportColumnMapping]
    duplicate_strategy: str = "skip"  # 'skip', 'update', 'create'


class CSVImportExecutionResponse(BaseModel):
    import_id: UUID
    status: str
    total_rows: int
    created_count: int
    updated_count: int
    skipped_count: int
    error_count: int
    errors: List[str] = Field(default_factory=list)


class LeadImportHistoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    workspace_id: UUID
    user_id: UUID
    user_name: Optional[str] = None
    filename: str
    status: str
    total_rows: int
    created_count: int
    updated_count: int
    skipped_count: int
    error_count: int
    created_at: datetime
    completed_at: Optional[datetime] = None


class PaginatedResponse(BaseModel):
    items: List[dict]
    page: int
    page_size: int
    total: int
    total_pages: int


# ============================================
# PHASE 4 — CAMPAIGN & SEQUENCE SCHEMAS
# ============================================
class CampaignCreate(BaseModel):
    workspace_id: UUID
    name: str = Field(..., min_length=1, max_length=255)
    mailbox_id: Optional[UUID] = None


class CampaignUpdate(BaseModel):
    name: Optional[str] = None
    status: Optional[str] = None  # DRAFT, SCHEDULED, ACTIVE, PAUSED, COMPLETED
    mailbox_id: Optional[UUID] = None


class CampaignResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    workspace_id: UUID
    mailbox_id: Optional[UUID] = None
    name: str
    status: str
    recipients_count: int = 0
    sent_count: int = 0
    replies_count: int = 0
    interested_count: int = 0
    bounced_count: int = 0
    created_at: datetime
    updated_at: datetime


class CampaignDetailResponse(CampaignResponse):
    sequences: List["SequenceResponse"] = Field(default_factory=list)


class SequenceCreate(BaseModel):
    campaign_id: UUID
    name: str = Field(default="Primary Sequence", max_length=255)


class SequenceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    campaign_id: UUID
    name: str
    created_at: datetime
    steps: List["SequenceStepResponse"] = Field(default_factory=list)


class SequenceStepCreate(BaseModel):
    step_type: str  # EMAIL, WAIT, CONDITION, END
    order_index: Optional[int] = None
    delay_days: int = 0
    subject_template: Optional[str] = None
    body_template: Optional[str] = None


class SequenceStepUpdate(BaseModel):
    step_type: Optional[str] = None
    order_index: Optional[int] = None
    delay_days: Optional[int] = None
    subject_template: Optional[str] = None
    body_template: Optional[str] = None


class SequenceStepResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    sequence_id: UUID
    order_index: int
    step_type: str
    delay_days: int = 0
    subject_template: Optional[str] = None
    body_template: Optional[str] = None
    created_at: datetime


class ReorderStepsRequest(BaseModel):
    step_ids: List[UUID]


# ============================================
# PHASE 5 — MAILBOX SCHEMAS
# ============================================
class MailboxCreate(BaseModel):
    workspace_id: UUID
    display_name: str = Field(..., min_length=1, max_length=255)
    from_name: str = Field(..., min_length=1, max_length=255)
    email: EmailStr
    smtp_host: str = Field(..., min_length=1)
    smtp_port: int = 587
    username: str = Field(..., min_length=1)
    password: str = Field(..., min_length=1)  # Will be encrypted server-side
    daily_limit: int = Field(default=100, ge=1, le=2000)
    is_default: bool = False


class MailboxUpdate(BaseModel):
    display_name: Optional[str] = None
    from_name: Optional[str] = None
    smtp_host: Optional[str] = None
    smtp_port: Optional[int] = None
    username: Optional[str] = None
    password: Optional[str] = None  # Re-encrypts if provided
    daily_limit: Optional[int] = None
    is_active: Optional[bool] = None


class MailboxResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    workspace_id: UUID
    display_name: str
    from_name: str
    email: str
    smtp_host: str
    smtp_port: int
    username: str
    is_active: bool
    is_default: bool
    daily_limit: int
    sent_today: int = 0
    created_at: datetime


class MailboxTestResponse(BaseModel):
    success: bool
    message: str


# ============================================
# PHASE 6 — CONVERSATION / INBOX SCHEMAS
# ============================================
class ConversationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    workspace_id: UUID
    lead_id: UUID
    lead_name: Optional[str] = None
    lead_email: Optional[str] = None
    lead_company: Optional[str] = None
    category: str = "UNCATEGORIZED"
    confidence: float = 0.0
    ai_suggested_reply: Optional[str] = None
    last_message_at: datetime
    created_at: datetime
    messages: List["MessageResponse"] = Field(default_factory=list)


class MessageCreate(BaseModel):
    sender: str = "user"  # 'user' or 'lead'
    subject: Optional[str] = None
    content: str = Field(..., min_length=1)


class MessageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    conversation_id: UUID
    sender: str
    subject: Optional[str] = None
    content: str
    created_at: datetime


class UpdateCategoryRequest(BaseModel):
    category: str  # INTERESTED, QUESTIONS, MEETING, NOT_INTERESTED, UNSUBSCRIBE, OUT_OF_OFFICE, UNCATEGORIZED


class AIReplyRequest(BaseModel):
    context: Optional[str] = None  # Extra context for AI generation


class AIReplyResponse(BaseModel):
    suggested_reply: str
    model_used: str


# ============================================
# PHASE 6 — CRM DEAL & PIPELINE SCHEMAS
# ============================================
class PipelineStageCreate(BaseModel):
    workspace_id: UUID
    name: str = Field(..., min_length=1, max_length=100)
    order_index: int = 0


class PipelineStageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    workspace_id: UUID
    name: str
    order_index: int
    deals_count: Optional[int] = 0
    total_value: Optional[float] = 0.0


class DealCreate(BaseModel):
    workspace_id: UUID
    lead_id: UUID
    stage_id: UUID
    title: str = Field(..., min_length=1, max_length=255)
    value: float = 0.0
    notes: Optional[str] = None


class DealUpdate(BaseModel):
    title: Optional[str] = None
    value: Optional[float] = None
    stage_id: Optional[UUID] = None
    notes: Optional[str] = None


class DealResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    workspace_id: UUID
    lead_id: UUID
    stage_id: UUID
    lead_name: Optional[str] = None
    lead_email: Optional[str] = None
    lead_company: Optional[str] = None
    stage_name: Optional[str] = None
    title: str
    value: float = 0.0
    notes: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class MoveStageRequest(BaseModel):
    stage_id: UUID


# ============================================
# PHASE 6 — ANALYTICS SCHEMAS
# ============================================
class AnalyticsSummaryResponse(BaseModel):
    total_leads: int = 0
    total_companies: int = 0
    active_campaigns: int = 0
    total_emails_sent: int = 0
    total_replies: int = 0
    total_interested: int = 0
    total_bounced: int = 0
    delivery_rate: float = 0.0
    reply_rate: float = 0.0
    interest_rate: float = 0.0
    bounce_rate: float = 0.0
    total_deals: int = 0
    pipeline_value: float = 0.0


class CampaignAnalyticsResponse(BaseModel):
    campaign_id: UUID
    campaign_name: str
    status: str
    recipients_count: int = 0
    sent_count: int = 0
    replies_count: int = 0
    interested_count: int = 0
    bounced_count: int = 0
    reply_rate: float = 0.0
    interest_rate: float = 0.0


class TimelineDataPoint(BaseModel):
    date: str  # ISO date string
    emails_sent: int = 0
    replies: int = 0
    bounced: int = 0


class AnalyticsTimelineResponse(BaseModel):
    period: str  # '7d', '30d', '90d'
    data: List[TimelineDataPoint] = Field(default_factory=list)


# ============================================
# PHASE 3 — AI ENGINE & ICP SCHEMAS
# ============================================
class AIHealthResponse(BaseModel):
    provider: str
    status: str  # HEALTHY, DEGRADED, UNAVAILABLE
    configured_model: str
    model_available: bool
    available_models: List[str] = Field(default_factory=list)
    url: Optional[str] = None
    error: Optional[str] = None


class ICPCreateRequest(BaseModel):
    workspace_id: UUID
    name: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = None
    target_industries: List[str] = Field(default_factory=list)
    target_locations: List[str] = Field(default_factory=list)
    target_company_sizes: List[str] = Field(default_factory=list)
    target_job_titles: List[str] = Field(default_factory=list)
    target_departments: List[str] = Field(default_factory=list)
    target_seniority: List[str] = Field(default_factory=list)
    keywords: List[str] = Field(default_factory=list)
    exclusions: List[str] = Field(default_factory=list)
    pain_points: List[str] = Field(default_factory=list)
    value_propositions: List[str] = Field(default_factory=list)
    status: Optional[str] = "ACTIVE"


class ICPUpdateRequest(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    target_industries: Optional[List[str]] = None
    target_locations: Optional[List[str]] = None
    target_company_sizes: Optional[List[str]] = None
    target_job_titles: Optional[List[str]] = None
    target_departments: Optional[List[str]] = None
    target_seniority: Optional[List[str]] = None
    keywords: Optional[List[str]] = None
    exclusions: Optional[List[str]] = None
    pain_points: Optional[List[str]] = None
    value_propositions: Optional[List[str]] = None
    status: Optional[str] = None


class ICPGenerateRequest(BaseModel):
    workspace_id: UUID
    description: str = Field(..., min_length=5)


class ICPResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    workspace_id: UUID
    name: str
    description: Optional[str] = None
    target_industries: List[str] = Field(default_factory=list)
    target_locations: List[str] = Field(default_factory=list)
    target_company_sizes: List[str] = Field(default_factory=list)
    target_job_titles: List[str] = Field(default_factory=list)
    target_departments: List[str] = Field(default_factory=list)
    target_seniority: List[str] = Field(default_factory=list)
    keywords: List[str] = Field(default_factory=list)
    exclusions: List[str] = Field(default_factory=list)
    pain_points: List[str] = Field(default_factory=list)
    value_propositions: List[str] = Field(default_factory=list)
    status: str = "ACTIVE"
    created_at: datetime
    updated_at: datetime


class LeadIntelligenceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    workspace_id: UUID
    lead_id: UUID
    icp_id: Optional[UUID] = None
    base_score: int
    ai_adjustment: int
    final_score: int
    qualified: bool
    confidence: float
    fit_summary: Optional[str] = None
    positive_signals: List[str] = Field(default_factory=list)
    negative_signals: List[str] = Field(default_factory=list)
    recommended_angle: Optional[str] = None
    missing_information: List[str] = Field(default_factory=list)
    model: Optional[str] = None
    prompt_version: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class CompanyIntelligenceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    workspace_id: UUID
    company_id: UUID
    summary: Optional[str] = None
    known_signals: List[str] = Field(default_factory=list)
    inferences: List[str] = Field(default_factory=list)
    potential_needs: List[str] = Field(default_factory=list)
    suggested_angles: List[str] = Field(default_factory=list)
    model: Optional[str] = None
    prompt_version: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class WorkspaceOfferingPayload(BaseModel):
    workspace_id: UUID
    name: str = Field(..., min_length=1)
    description: Optional[str] = None
    value_proposition: Optional[str] = None
    target_problems: List[str] = Field(default_factory=list)
    key_benefits: List[str] = Field(default_factory=list)
    proof_points: List[str] = Field(default_factory=list)
    cta_preferences: List[str] = Field(default_factory=list)


class WorkspaceOfferingResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    workspace_id: UUID
    name: str
    description: Optional[str] = None
    value_proposition: Optional[str] = None
    target_problems: List[str] = Field(default_factory=list)
    key_benefits: List[str] = Field(default_factory=list)
    proof_points: List[str] = Field(default_factory=list)
    cta_preferences: List[str] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class BatchLeadAnalyzeRequest(BaseModel):
    workspace_id: UUID
    lead_ids: List[UUID] = Field(..., min_items=1)
    icp_id: Optional[UUID] = None


class GenerateEmailDraftRequest(BaseModel):
    tone: Optional[str] = "Professional"
    objective: Optional[str] = "Book discovery conversation"
    desired_cta: Optional[str] = "Open to a quick chat?"
    length: Optional[str] = "Concise (under 120 words)"


# ============================================
# PHASE 6 — AUTOMATION, WEBHOOK, API KEY & INTEGRATION SCHEMAS
# ============================================

class EventCreatePayload(BaseModel):
    workspace_id: UUID
    type: str = Field(..., min_length=1)
    entity_type: Optional[str] = None
    entity_id: Optional[UUID] = None
    payload: Dict[str, Any] = Field(default_factory=dict)
    idempotency_key: Optional[str] = None


class EventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    workspace_id: UUID
    type: str
    entity_type: Optional[str] = None
    entity_id: Optional[UUID] = None
    payload: Dict[str, Any] = Field(default_factory=dict)
    idempotency_key: Optional[str] = None
    occurred_at: datetime
    processed_at: Optional[datetime] = None


class AutomationStepSchema(BaseModel):
    id: Optional[UUID] = None
    position: int = 1
    type: str = Field(..., min_length=1) # ADD_TAG, REMOVE_TAG, CHANGE_LEAD_STATUS, CREATE_TASK, CREATE_DEAL, MOVE_DEAL, SEND_WEBHOOK, TRIGGER_N8N, PAUSE_CAMPAIGN_LEAD, AI_QUALIFY
    config: Dict[str, Any] = Field(default_factory=dict)


class AutomationCreatePayload(BaseModel):
    workspace_id: UUID
    name: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = None
    status: Optional[str] = "DRAFT" # DRAFT, ACTIVE, PAUSED
    trigger_type: str = Field(..., min_length=1)
    trigger_config: Dict[str, Any] = Field(default_factory=dict)
    steps: List[AutomationStepSchema] = Field(default_factory=list)


class AutomationUpdatePayload(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    status: Optional[str] = None
    trigger_type: Optional[str] = None
    trigger_config: Optional[Dict[str, Any]] = None
    steps: Optional[List[AutomationStepSchema]] = None


class AutomationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    workspace_id: UUID
    name: str
    description: Optional[str] = None
    status: str
    trigger_type: str
    trigger_config: Dict[str, Any] = Field(default_factory=dict)
    steps: List[AutomationStepSchema] = Field(default_factory=list)
    last_run_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime


class AutomationStepRunResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    automation_run_id: UUID
    automation_step_id: UUID
    status: str
    input_summary: Optional[Dict[str, Any]] = None
    output_summary: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None
    started_at: datetime
    completed_at: Optional[datetime] = None


class AutomationRunResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    workspace_id: UUID
    automation_id: UUID
    event_id: Optional[UUID] = None
    status: str
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    error_message: Optional[str] = None
    step_runs: List[AutomationStepRunResponse] = Field(default_factory=list)
    created_at: datetime


class WebhookCreatePayload(BaseModel):
    workspace_id: UUID
    name: str = Field(..., min_length=1, max_length=255)
    url: str = Field(..., min_length=10)
    events_subscribed: List[str] = Field(default_factory=lambda: ["*"])


class WebhookUpdatePayload(BaseModel):
    name: Optional[str] = None
    url: Optional[str] = None
    status: Optional[str] = None
    events_subscribed: Optional[List[str]] = None


class WebhookEndpointResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    workspace_id: UUID
    name: str
    url: str
    status: str
    events_subscribed: List[str] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class WebhookDeliveryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    workspace_id: UUID
    webhook_endpoint_id: UUID
    event_id: Optional[UUID] = None
    status: str
    http_status: Optional[int] = None
    attempt_count: int
    last_attempt_at: Optional[datetime] = None
    next_retry_at: Optional[datetime] = None
    created_at: datetime


class APIKeyCreatePayload(BaseModel):
    workspace_id: UUID
    name: str = Field(..., min_length=1, max_length=255)
    permissions: List[str] = Field(..., min_items=1)
    expires_in_days: Optional[int] = None


class APIKeyCreateResponse(BaseModel):
    id: UUID
    workspace_id: UUID
    name: str
    raw_key: str # Displayed ONCE to user
    key_prefix: str
    permissions: List[str]
    created_at: datetime


class APIKeyResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    workspace_id: UUID
    name: str
    key_prefix: str
    permissions: List[str]
    last_used_at: Optional[datetime] = None
    expires_at: Optional[datetime] = None
    created_at: datetime
    revoked_at: Optional[datetime] = None


class IntegrationsStatusResponse(BaseModel):
    ollama: Dict[str, Any]
    smtp: Dict[str, Any]
    n8n: Dict[str, Any]
    minio: Dict[str, Any]
    webhooks: Dict[str, Any]
    api: Dict[str, Any]



