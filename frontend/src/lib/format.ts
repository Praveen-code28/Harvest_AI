/* Presentation helpers: currency, dates and status labels/tones. */

export function inr(value: number | null | undefined, maximumFractionDigits = 0): string {
  if (value === null || value === undefined || Number.isNaN(value)) return "—";
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits,
    minimumFractionDigits: 0,
  }).format(value);
}

export function num(value: number | null | undefined, digits = 0): string {
  if (value === null || value === undefined || Number.isNaN(value)) return "—";
  return new Intl.NumberFormat("en-IN", { maximumFractionDigits: digits }).format(value);
}

export function formatDate(value: string | null | undefined): string {
  if (!value) return "—";
  const d = new Date(value.length <= 10 ? `${value}T00:00:00` : value);
  if (Number.isNaN(d.getTime())) return value;
  return d.toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" });
}

export function formatDateTime(value: string | null | undefined): string {
  if (!value) return "—";
  const d = new Date(value.endsWith("Z") || value.includes("+") ? value : `${value}Z`);
  if (Number.isNaN(d.getTime())) return value;
  return d.toLocaleString("en-IN", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
}

export function relativeDays(value: string | null | undefined): string {
  if (!value) return "";
  const then = new Date(value.length <= 10 ? `${value}T00:00:00` : value).getTime();
  const days = Math.round((then - Date.now()) / 86400000);
  if (days < 0) return `${Math.abs(days)}d ago`;
  if (days === 0) return "today";
  return `in ${days}d`;
}

export interface StatusMeta {
  label: string;
  className: string;
}

const NEUTRAL = "bg-stone-100 text-stone-600";
const GREEN = "bg-forest-100 text-forest-800";
const AMBER = "bg-amber-100 text-amber-800";
const RED = "bg-red-100 text-red-700";
const BLUE = "bg-sky-100 text-sky-800";
const PURPLE = "bg-violet-100 text-violet-700";

const STATUS_MAP: Record<string, StatusMeta> = {
  // listings
  available: { label: "Available", className: GREEN },
  reserved: { label: "Reserved", className: AMBER },
  sold_out: { label: "Sold out", className: NEUTRAL },
  archived: { label: "Archived", className: NEUTRAL },
  // purchase requests and bookings
  requested: { label: "Requested", className: AMBER },
  pending: { label: "Pending", className: AMBER },
  accepted: { label: "Accepted", className: GREEN },
  rejected: { label: "Rejected", className: RED },
  withdrawn: { label: "Withdrawn", className: NEUTRAL },
  // orders
  confirmed: { label: "Confirmed", className: GREEN },
  dispatched: { label: "Dispatched", className: BLUE },
  delivered: { label: "Delivered", className: BLUE },
  completed: { label: "Completed", className: GREEN },
  cancelled: { label: "Cancelled", className: RED },
  disputed: { label: "Disputed", className: PURPLE },
  // surplus
  active: { label: "Active", className: AMBER },
  claimed: { label: "Claimed", className: GREEN },
  expired: { label: "Expired", className: NEUTRAL },
  // storage and transport lifecycles
  checked_in: { label: "Checked in", className: BLUE },
  pickup_assigned: { label: "Pickup assigned", className: BLUE },
  picked_up: { label: "Picked up", className: BLUE },
  in_transit: { label: "In transit", className: BLUE },
  unavailable: { label: "Unavailable", className: NEUTRAL },
  inactive: { label: "Inactive", className: NEUTRAL },
  read: { label: "Read", className: NEUTRAL },
  unread: { label: "Unread", className: AMBER },
  // payments
  paid: { label: "Paid", className: GREEN },
  unpaid: { label: "Unpaid", className: AMBER },
};

export function statusMeta(status: string): StatusMeta {
  return STATUS_MAP[status] ?? { label: status.replace(/_/g, " "), className: NEUTRAL };
}

export const FACTOR_LABELS: Record<string, string> = {
  crop_match: "Crop match",
  quantity_fit: "Quantity fit",
  proximity: "Proximity",
  price_fit: "Price fit",
  quality_fit: "Quality fit",
  delivery_fit: "Delivery fit",
  urgency_fit: "Urgency & readiness",
  buyer_trust: "Buyer trust",
};

export const FACTOR_HINTS: Record<string, string> = {
  crop_match: "Buyer's recorded crop preferences vs. this crop, or prior purchases.",
  quantity_fit: "Buyer's monthly purchase volume compared with the remaining lot quantity.",
  proximity: "Great-circle distance from the farm; falls back to district/state when coordinates are missing.",
  price_fit: "Asking price compared with the buyer's recorded maximum price.",
  quality_fit: "Listing grade compared with grades the buyer has previously purchased.",
  delivery_fit: "Buyer's pickup vs. delivery preference and distance feasibility.",
  urgency_fit: "Buyer's completion track record and speed — important for time-critical lots.",
  buyer_trust: "Account verification, GST registration, business identity and ratings.",
};
