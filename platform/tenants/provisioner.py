import uuid
import hashlib
import logging
from typing import Optional, List, Dict, Any, Tuple
from pydantic import BaseModel
from datetime import datetime

logger = logging.getLogger(__name__)

# Mocked DB storage mapping for demonstration
# In production, this uses SQLAlchemy with the `tenants` table
TENANT_DB = {}

# Replicate shared types conceptually
class ThresholdConfig(BaseModel):
    cold_start_value: float = 25.0
    min_decisions_before_adapting: int = 10
    min_clamp: float = 10.0
    max_clamp: float = 40.0

class WebhookConfig(BaseModel):
    id: str
    url: str
    events: List[str]

class TenantRecord(BaseModel):
    tenant_id: str
    name: str
    created_at: datetime
    status: str # active | suspended | deprovisioning
    api_key_hash: str
    workflow_types: List[str]
    threshold_config: ThresholdConfig
    llm_provider: str
    retention_days: int
    notification_channels: List[WebhookConfig]

class TenantCreateRequest(BaseModel):
    name: str
    llm_provider: str = 'ollama'
    retention_days: int = 30

class TenantConfigUpdate(BaseModel):
    threshold_config: Optional[ThresholdConfig] = None
    llm_provider: Optional[str] = None
    retention_days: Optional[int] = None
    notification_channels: Optional[List[WebhookConfig]] = None

class WorkflowTypeConfig(BaseModel):
    workflow_type: str
    enabled: bool
    provisioned_at: datetime

class TenantProvisioner:
    """
    Handles provisioning and lifecycle of multi-tenant workspaces.
    """

    async def create_tenant(self, config: TenantCreateRequest, db_session = None) -> Tuple[TenantRecord, str]:
        """Creates a tenant and returns the record and plaintext API key."""
        tenant_id = str(uuid.uuid4())
        raw_key = f"ak_{uuid.uuid4().hex}"
        key_hash = hashlib.sha256(raw_key.encode()).hexdigest()

        record = TenantRecord(
            tenant_id=tenant_id,
            name=config.name,
            created_at=datetime.utcnow(),
            status="active",
            api_key_hash=key_hash,
            workflow_types=[],
            threshold_config=ThresholdConfig(),
            llm_provider=config.llm_provider,
            retention_days=config.retention_days,
            notification_channels=[]
        )
        
        # Save to DB
        TENANT_DB[tenant_id] = record
        logger.info(f"Created tenant {tenant_id} ({config.name})")
        return record, raw_key

    async def get_tenant(self, tenant_id: str, db_session = None) -> Optional[TenantRecord]:
        return TENANT_DB.get(tenant_id)

    async def update_tenant_config(self, tenant_id: str, config: TenantConfigUpdate, db_session = None) -> TenantRecord:
        record = TENANT_DB.get(tenant_id)
        if not record:
            raise ValueError("Tenant not found")
            
        update_data = config.dict(exclude_unset=True)
        for key, value in update_data.items():
            setattr(record, key, value)
            
        logger.info(f"Updated configuration for tenant {tenant_id}")
        return record

    async def provision_workflow_type(self, tenant_id: str, workflow_type: str, db_session = None) -> WorkflowTypeConfig:
        record = TENANT_DB.get(tenant_id)
        if not record:
            raise ValueError("Tenant not found")
            
        if workflow_type not in record.workflow_types:
            record.workflow_types.append(workflow_type)
            
        logger.info(f"Provisioned workflow type {workflow_type} for tenant {tenant_id}")
        return WorkflowTypeConfig(
            workflow_type=workflow_type,
            enabled=True,
            provisioned_at=datetime.utcnow()
        )

    async def rotate_api_key(self, tenant_id: str, db_session = None) -> str:
        record = TENANT_DB.get(tenant_id)
        if not record:
            raise ValueError("Tenant not found")
            
        raw_key = f"ak_{uuid.uuid4().hex}"
        key_hash = hashlib.sha256(raw_key.encode()).hexdigest()
        
        record.api_key_hash = key_hash
        logger.warning(f"Rotated API key for tenant {tenant_id}")
        return raw_key

    async def deprovision_tenant(self, tenant_id: str, db_session = None) -> None:
        record = TENANT_DB.get(tenant_id)
        if not record:
            raise ValueError("Tenant not found")
            
        record.status = "deprovisioning"
        # Background workers should pick up status='deprovisioning' and handle data scrubbing
        logger.warning(f"Marked tenant {tenant_id} for deprovisioning")

