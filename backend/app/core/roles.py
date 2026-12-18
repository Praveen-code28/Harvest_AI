"""Role definitions and role groups used across the platform."""
from enum import Enum


class RoleName(str, Enum):
    FARMER = "farmer"
    BUYER = "buyer"
    WHOLESALER = "wholesaler"
    RETAILER = "retailer"
    PROCESSOR = "processor"
    FPO_ADMIN = "fpo_admin"
    STORAGE_PROVIDER = "storage_provider"
    TRANSPORT_PROVIDER = "transport_provider"
    ADMIN = "admin"


ROLE_LABELS = {
    RoleName.FARMER: "Farmer",
    RoleName.BUYER: "Buyer",
    RoleName.WHOLESALER: "Wholesaler",
    RoleName.RETAILER: "Retailer",
    RoleName.PROCESSOR: "Food Processor",
    RoleName.FPO_ADMIN: "FPO Administrator",
    RoleName.STORAGE_PROVIDER: "Storage Provider",
    RoleName.TRANSPORT_PROVIDER: "Transport Provider",
    RoleName.ADMIN: "Platform Administrator",
}

# Buyers of different kinds share the purchasing workflows.
BUYER_ROLES = {
    RoleName.BUYER,
    RoleName.WHOLESALER,
    RoleName.RETAILER,
    RoleName.PROCESSOR,
}

SELLER_ROLES = {RoleName.FARMER, RoleName.FPO_ADMIN}

PROVIDER_ROLES = {RoleName.STORAGE_PROVIDER, RoleName.TRANSPORT_PROVIDER}

ALL_ROLES = {r for r in RoleName}


def as_values(roles) -> set[str]:
    return {r.value if isinstance(r, RoleName) else str(r) for r in roles}
