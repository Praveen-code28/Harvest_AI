"""Import every model so SQLAlchemy metadata is complete."""
from app.models.catalog import Crop, CropCategory  # noqa: F401
from app.models.intelligence import (  # noqa: F401
    BuyerRecommendation,
    ForecastResult,
    PriceRecord,
    SurplusAlert,
)
from app.models.logistics import (  # noqa: F401
    StorageBooking,
    StorageFacility,
    StorageInventory,
    StorageProviderProfile,
    TransportBooking,
    TransportBookingEvent,
    TransportProvider,
    Vehicle,
)
from app.models.marketplace import (  # noqa: F401
    Dispute,
    Order,
    OrderItem,
    Payment,
    ProductImage,
    ProduceListing,
    PurchaseRequest,
    Review,
    Transaction,
)
from app.models.system import (  # noqa: F401
    AuditLog,
    Notification,
    PasswordResetToken,
    SupportTicket,
    SystemSetting,
)
from app.models.user import (  # noqa: F401
    BuyerProfile,
    FarmerProfile,
    FPOMember,
    Organization,
    Role,
    User,
)
