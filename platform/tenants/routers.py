from fastapi import APIRouter, Depends, HTTPException, Header, status
from typing import List, Dict, Any

from .provisioner import (
    TenantProvisioner, 
    TenantCreateRequest, 
    TenantConfigUpdate, 
    TenantRecord
)

router = APIRouter(prefix="/admin/tenants", tags=["Admin/Tenants"])
provisioner = TenantProvisioner()

# Dependency to verify the Admin key for platform administration operations
async def verify_admin_key(x_admin_key: str = Header(...)):
    import os
    expected_key = os.getenv("PLATFORM_ADMIN_KEY", "default-admin-key")
    if x_admin_key != expected_key:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, 
            detail="Invalid Admin Key"
        )
    return True

@router.post("", response_model=Dict[str, Any], status_code=status.HTTP_201_CREATED)
async def create_tenant(request: TenantCreateRequest, admin: bool = Depends(verify_admin_key)):
    """Admin-only: Create a new tenant workspace."""
    record, raw_key = await provisioner.create_tenant(request)
    return {
        "tenant": record.dict(),
        "api_key": raw_key,
        "message": "Store api_key securely. It will not be shown again."
    }

@router.get("/{tenant_id}", response_model=TenantRecord)
async def get_tenant(tenant_id: str, admin: bool = Depends(verify_admin_key)):
    record = await provisioner.get_tenant(tenant_id)
    if not record:
        raise HTTPException(status_code=404, detail="Tenant not found")
    return record

@router.patch("/{tenant_id}/config", response_model=TenantRecord)
async def update_tenant_config(tenant_id: str, config: TenantConfigUpdate, admin: bool = Depends(verify_admin_key)):
    try:
        return await provisioner.update_tenant_config(tenant_id, config)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))

@router.post("/{tenant_id}/workflow-types")
async def provision_workflow_type(tenant_id: str, payload: Dict[str, str], admin: bool = Depends(verify_admin_key)):
    try:
        workflow_type = payload.get("workflow_type")
        if not workflow_type:
            raise HTTPException(status_code=400, detail="workflow_type is required")
        wtc = await provisioner.provision_workflow_type(tenant_id, workflow_type)
        return wtc.dict()
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))

@router.post("/{tenant_id}/rotate-key")
async def rotate_api_key(tenant_id: str, admin: bool = Depends(verify_admin_key)):
    try:
        new_key = await provisioner.rotate_api_key(tenant_id)
        return {"new_api_key": new_key, "message": "Store new_api_key securely."}
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))

@router.delete("/{tenant_id}")
async def deprovision_tenant(tenant_id: str, admin: bool = Depends(verify_admin_key)):
    try:
        await provisioner.deprovision_tenant(tenant_id)
        return {"message": f"Tenant {tenant_id} marked for deprovisioning"}
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))

@router.get("/{tenant_id}/onboarding-status")
async def get_onboarding_status(tenant_id: str, admin: bool = Depends(verify_admin_key)):
    """
    Returns a checklist to determine if a newly provisioned tenant is ready.
    """
    record = await provisioner.get_tenant(tenant_id)
    if not record:
        raise HTTPException(status_code=404, detail="Tenant not found")

    # Mock resolving these properties based on DB lookups and third-party checks
    status_checklist = {
        "docusign_configured": True,  # Would query OAuth token validity
        "livekit_configured": False,  # Would query Callum connection
        "llm_provider_tested": True,
        "first_canary_passed": False
    }
    
    return status_checklist
