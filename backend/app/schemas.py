from datetime import date

from pydantic import BaseModel, ConfigDict, EmailStr, Field, model_validator


class RegisterRequest(BaseModel):
    username: str | None = Field(default=None, min_length=4, max_length=32, pattern=r"^[a-zA-Z0-9_]+$")
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=120)
    phone: str = Field(default="", max_length=30, pattern=r"^$|^[+0-9][0-9+ -]{7,29}$")
    birth_date: date | None = None
    gender: str = Field(default="prefer_not_to_say", pattern=r"^(male|female|prefer_not_to_say)$")
    account_type: str = Field(default="buyer", pattern=r"^(buyer|seller)$")
    password: str = Field(min_length=10, max_length=128)
    business_name: str | None = Field(default=None, min_length=2, max_length=160)
    store_name: str | None = Field(default=None, min_length=2, max_length=160)
    product_categories: list[str] = Field(default_factory=list, max_length=20)
    nib_number: str | None = Field(default=None, pattern=r"^\d{13}$")
    business_entity_type: str | None = Field(default=None, max_length=30)
    kbli_code: str | None = Field(default=None, pattern=r"^\d{5,10}$")
    business_address: str | None = Field(default=None, min_length=10, max_length=500)
    mall_opt_in: bool = False
    homepage_ads_opt_in: bool = False
    game_promotion_opt_in: bool = False
    event_interests: list[str] = Field(default_factory=list, max_length=20)

    @model_validator(mode="after")
    def validate_seller_registration(self):
        if self.birth_date and self.birth_date >= date.today():
            raise ValueError("Tanggal lahir harus sebelum hari ini")
        if self.account_type == "seller":
            required = {
                "business_name": self.business_name,
                "store_name": self.store_name,
                "nib_number": self.nib_number,
                "business_entity_type": self.business_entity_type,
                "kbli_code": self.kbli_code,
                "business_address": self.business_address,
            }
            missing = [name for name, value in required.items() if not value]
            if missing:
                raise ValueError("Data seller belum lengkap: " + ", ".join(missing))
            if not self.product_categories:
                raise ValueError("Pilih minimal satu kategori produk")
        return self

    referral_code: str | None = Field(default=None, min_length=4, max_length=24, pattern=r"^[A-Za-z0-9_-]+$")


class LoginRequest(BaseModel):
    username: str | None = Field(default=None, min_length=4, max_length=320)
    email: EmailStr | None = None
    password: str = Field(min_length=1, max_length=128)

    @model_validator(mode="after")
    def require_login_identifier(self):
        if not (self.username or self.email):
            raise ValueError("Username wajib diisi")
        return self


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    email: EmailStr
    username: str
    full_name: str
    role: str
    status: str
    phone: str
    birth_date: date | None = None
    gender: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


class SellerApplicationCreate(BaseModel):
    business_name: str = Field(min_length=2, max_length=160)
    contact_phone: str = Field(min_length=8, max_length=30)
    description: str = Field(default="", max_length=1000)
    store_name: str = Field(default="", max_length=160)
    product_categories: list[str] = Field(default_factory=list, max_length=20)
    mall_opt_in: bool = False
    homepage_ads_opt_in: bool = False
    game_promotion_opt_in: bool = False
    event_interests: list[str] = Field(default_factory=list, max_length=20)


class SellerApplicationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    business_name: str
    contact_phone: str
    description: str
    status: str
    store_name: str = ""
    product_categories: str = ""
    mall_opt_in: bool = False
    homepage_ads_opt_in: bool = False
    game_promotion_opt_in: bool = False
    event_interests: str = ""
    legal_status: str = "missing"
    nib_number: str | None = None


class SellerProgramPreferencesUpdate(BaseModel):
    mall_opt_in: bool = False
    homepage_ads_opt_in: bool = False
    game_promotion_opt_in: bool = False
    event_interests: list[str] = Field(default_factory=list, max_length=20)


class StoreCreate(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    slug: str = Field(min_length=3, max_length=180, pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
    description: str = Field(default="", max_length=1000)


class StoreResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    slug: str
    description: str
    status: str


class ProductCreate(BaseModel):
    name: str = Field(min_length=2, max_length=180)
    slug: str = Field(min_length=3, max_length=200, pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
    description: str = Field(default="", max_length=3000)
    image_url: str | None = Field(default=None, max_length=1000, pattern=r"^https://[^\s]+$")
    category_name: str = Field(default="Umum", min_length=2, max_length=100)
    price_idr: int = Field(gt=0, le=1_000_000_000)
    stock_quantity: int = Field(ge=0, le=10_000_000)


class ProductResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    store_id: int
    name: str
    slug: str
    description: str
    image_url: str | None = None
    category_name: str
    price_idr: int
    stock_quantity: int
    status: str


class CartItemCreate(BaseModel):
    product_id: int = Field(gt=0)
    quantity: int = Field(default=1, ge=1, le=100)


class CartItemUpdate(BaseModel):
    quantity: int = Field(ge=1, le=100)


class CartLineResponse(BaseModel):
    product_id: int
    product_name: str
    unit_price_idr: int
    quantity: int
    line_total_idr: int


class CartResponse(BaseModel):
    items: list[CartLineResponse]
    total_quantity: int
    total_amount_idr: int


class CheckoutRequest(BaseModel):
    shipping_address: str | None = Field(default=None, min_length=10, max_length=1000)
    address_id: int | None = Field(default=None, gt=0)
    payment_method: str = Field(default="bank_transfer", pattern=r"^(qris|bank_transfer|ewallet|cod)$")
    voucher_redemption_code: str | None = Field(default=None, min_length=8, max_length=40, pattern=r"^RV-[A-Fa-f0-9]{12}$")
    affiliate_code: str | None = Field(default=None, min_length=6, max_length=32, pattern=r"^[A-Za-z0-9]+$")

    @model_validator(mode="after")
    def require_delivery_address(self):
        # Normalize manual addresses before they are persisted on the order.
        # Whitespace-only input must not pass validation as a usable address.
        if self.shipping_address is not None:
            self.shipping_address = self.shipping_address.strip()
        if self.address_id is None and not self.shipping_address:
            raise ValueError("Pilih alamat tersimpan atau isi alamat pengiriman")
        return self


class OrderItemResponse(BaseModel):
    product_id: int
    store_id: int
    product_name: str
    unit_price_idr: int
    quantity: int


class OrderShipmentResponse(BaseModel):
    store_id: int
    status: str
    courier_name: str | None = None
    tracking_number: str | None = None
    shipped_at: str | None = None


class OrderResponse(BaseModel):
    order_number: str
    status: str
    payment_status: str
    payment_method: str
    total_amount_idr: int
    subtotal_amount_idr: int = 0
    discount_amount_idr: int = 0
    shipping_address: str
    items: list[OrderItemResponse]
    shipments: list[OrderShipmentResponse] = Field(default_factory=list)


class SellerOrderStatusUpdate(BaseModel):
    status: str = Field(pattern=r"^(processing|shipped|completed|cancelled)$")


class SellerShipmentUpdate(BaseModel):
    courier_name: str = Field(min_length=2, max_length=80)
    tracking_number: str = Field(min_length=3, max_length=100)


class SellerOrderResponse(BaseModel):
    seller_order_id: int
    order_number: str
    store_id: int
    status: str
    total_amount_idr: int
    shipping_address: str
    courier_name: str | None = None
    tracking_number: str | None = None
    shipped_at: str | None = None
    items: list[OrderItemResponse]


class ProductStatusUpdate(BaseModel):
    status: str = Field(pattern=r"^(active|archived)$")


class ProductReviewCreate(BaseModel):
    order_number: str = Field(min_length=8, max_length=40)
    rating: int = Field(ge=1, le=5)
    title: str = Field(default="", max_length=120)
    comment: str = Field(default="", max_length=2000)


class ProductReviewResponse(BaseModel):
    id: int
    product_id: int
    user_id: int
    rating: int
    title: str
    comment: str
    created_at: str


class WishlistItemResponse(BaseModel):
    product_id: int
    product_name: str
    slug: str
    price_idr: int
    stock_quantity: int
    created_at: str


class ReferralProfileResponse(BaseModel):
    code: str
    is_active: bool
    referral_count: int


class ReferralAttributionResponse(BaseModel):
    referred_user_id: int
    referred_name: str
    created_at: str


class ProductUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=180)
    slug: str | None = Field(default=None, min_length=3, max_length=200, pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
    description: str | None = Field(default=None, max_length=3000)
    image_url: str | None = Field(default=None, max_length=1000, pattern=r"^https://[^\s]+$")
    category_name: str | None = Field(default=None, min_length=2, max_length=100)
    price_idr: int | None = Field(default=None, gt=0, le=1_000_000_000)
    stock_quantity: int | None = Field(default=None, ge=0, le=10_000_000)
