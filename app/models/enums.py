"""
BPK Hub — Python Enums matching Prisma schema enums.
"""
import enum


class UserRole(str, enum.Enum):
    USER = "USER"
    ADMIN = "ADMIN"
    SUPER_ADMIN = "SUPER_ADMIN"


class UserStatus(str, enum.Enum):
    PENDING = "PENDING"
    ACTIVE = "ACTIVE"
    SUSPENDED = "SUSPENDED"
    WITHDRAWN = "WITHDRAWN"


class ProductStatus(str, enum.Enum):
    DRAFT = "DRAFT"
    ACTIVE = "ACTIVE"
    INACTIVE = "INACTIVE"


class AnnouncementStatus(str, enum.Enum):
    OPEN = "OPEN"
    CLOSED = "CLOSED"
    UPCOMING = "UPCOMING"


class CommodityType(str, enum.Enum):
    WHEAT_FLOUR = "WHEAT_FLOUR"
    SUGAR = "SUGAR"
    SOYBEAN_OIL = "SOYBEAN_OIL"
    RICE = "RICE"
    MILK = "MILK"
    EGG = "EGG"
    PORK = "PORK"
    CHICKEN = "CHICKEN"


class InquiryType(str, enum.Enum):
    QUOTE = "QUOTE"
    CONTACT = "CONTACT"
    AS = "AS"


class InquiryStatus(str, enum.Enum):
    RECEIVED = "RECEIVED"
    IN_PROGRESS = "IN_PROGRESS"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"


class BoardType(str, enum.Enum):
    FREE = "FREE"
    QUESTION = "QUESTION"
    INFO = "INFO"
    JOB = "JOB"


class PostStatus(str, enum.Enum):
    ACTIVE = "ACTIVE"
    HIDDEN = "HIDDEN"
    DELETED = "DELETED"


class ScrapTargetType(str, enum.Enum):
    ANNOUNCEMENT = "ANNOUNCEMENT"
    PRODUCT = "PRODUCT"
    POST = "POST"


class NotificationType(str, enum.Enum):
    ANNOUNCEMENT_NEW = "ANNOUNCEMENT_NEW"
    INQUIRY_STATUS = "INQUIRY_STATUS"
    COMMENT_REPLY = "COMMENT_REPLY"
    SYSTEM = "SYSTEM"
    PRICE_ALERT = "PRICE_ALERT"


class NewsType(str, enum.Enum):
    NEWS = "NEWS"
    NOTICE = "NOTICE"


class FileTargetType(str, enum.Enum):
    INQUIRY = "INQUIRY"
    POST = "POST"
    NEWS = "NEWS"
    PRODUCT = "PRODUCT"


class AiPackagingType(str, enum.Enum):
    """포장형태 12유형 코드"""
    STAND_POUCH = "stand_pouch"
    THREE_SIDE_SEAL = "three_side_seal"
    VACUUM_PACK = "vacuum_pack"
    STICK_PACK = "stick_pack"
    PILLOW_BAG = "pillow_bag"
    CUP_TRAY_SEAL = "cup_tray_seal"
    CAN_BOTTLE = "can_bottle"
    TUBE = "tube"
    MASK_PACK = "mask_pack"
    SPOUT_POUCH = "spout_pouch"
    LIQUID_SACHET = "liquid_sachet"
    TRIANGLE_TEABAG = "triangle_teabag"


class AiContentType(str, enum.Enum):
    """내용물 유형 코드"""
    POWDER = "powder"
    GRANULE = "granule"
    LIQUID = "liquid"
    PASTE = "paste"
    SOLID = "solid"
