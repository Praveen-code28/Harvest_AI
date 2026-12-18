import { api, qs } from "./api";
import type { Paginated } from "../types";

export type StorageFacilityType = "cold" | "dry" | "controlled_atmosphere";
export type StorageBookingStatus = "requested" | "confirmed" | "checked_in" | "completed" | "rejected" | "cancelled";
export type StorageBookingActionName = "confirm" | "reject" | "check_in" | "complete" | "cancel";

export interface LogisticsCrop {
  id: number;
  name: string;
  default_storage_type: string;
  is_perishable: boolean;
}

export interface StorageProviderProfile {
  id: number;
  user_id: number;
  company_name: string;
  contact_person: string;
  contact_phone: string;
  address: string;
  district: string;
  state: string;
  service_areas: string[];
  is_active: boolean;
  is_verified: boolean;
  is_demo?: boolean;
}

export interface StorageFacility {
  id: number;
  provider_id: number;
  name: string;
  facility_type: StorageFacilityType;
  address: string;
  district: string;
  state: string;
  latitude: number | null;
  longitude: number | null;
  total_capacity_tonnes: number;
  available_capacity_tonnes: number;
  occupied_capacity_tonnes: number;
  utilization_pct: number;
  price_per_tonne_month: number;
  billing_unit: string;
  suitable_crops: string[];
  temperature_range: string;
  humidity_range: string;
  contact_phone: string;
  is_active: boolean;
  is_verified: boolean;
  is_demo: boolean;
  provider?: {
    company_name: string;
    full_name: string;
    phone: string;
    is_verified: boolean;
  };
}

export interface StorageBooking {
  id: number;
  facility_id: number;
  facility: {
    name: string;
    district: string;
    state: string;
    facility_type: StorageFacilityType;
    price_per_tonne_month: number;
    provider_id: number;
  } | null;
  farmer_id: number;
  farmer: { full_name: string; phone: string } | null;
  crop_id: number;
  crop: string;
  quantity_tonnes: number;
  start_date: string | null;
  end_date: string | null;
  duration_days: number;
  total_cost: number;
  billing_unit: string;
  status: StorageBookingStatus;
  notes: string;
  is_demo: boolean;
  created_at: string | null;
  updated_at: string | null;
}

export interface StorageProviderOverview {
  profile: StorageProviderProfile;
  facilities: StorageFacility[];
  recent_bookings: StorageBooking[];
  summary: {
    facilities: number;
    active_facilities: number;
    total_capacity_tonnes: number;
    available_capacity_tonnes: number;
    occupied_capacity_tonnes: number;
    utilization_pct: number;
    bookings: number;
    pending_requests: number;
    confirmed_bookings: number;
    checked_in_bookings: number;
    completed_bookings: number;
    cancelled_bookings: number;
    demo_bookings: number;
    booked_value: number;
    completed_value: number;
  };
  note: string;
}

export interface StorageQuote {
  compatibility: { compatible: boolean; reason: string };
  capacity: { capacity_ok: boolean; available_tonnes: number };
  dates_ok: boolean;
  cost: {
    duration_days: number;
    billable_months: number;
    total_cost: number;
    pricing_rule: string;
  };
  can_book: boolean;
  note: string;
}

export interface StorageFacilityFilters {
  q?: string;
  facility_type?: StorageFacilityType | "";
  district?: string;
  state?: string;
  crop_id?: number | "";
  min_available_tonnes?: number | "";
  max_price?: number | "";
  sort?: "price_asc" | "price_desc" | "capacity";
  page?: number;
  page_size?: number;
}

export interface StorageFacilityCreatePayload {
  name: string;
  facility_type: StorageFacilityType;
  address: string;
  district: string;
  state: string;
  latitude?: number | null;
  longitude?: number | null;
  total_capacity_tonnes: number;
  price_per_tonne_month: number;
  suitable_crops: string[];
  temperature_range: string;
  humidity_range: string;
  contact_phone: string;
}

export type StorageFacilityUpdatePayload = Partial<StorageFacilityCreatePayload> & {
  available_capacity_tonnes?: number;
  is_active?: boolean;
};

export interface StorageProviderProfileUpdatePayload {
  company_name?: string;
  contact_person?: string;
  contact_phone?: string;
  address?: string;
  district?: string;
  state?: string;
  service_areas?: string[];
}

export interface StorageQuotePayload {
  facility_id: number;
  crop_id: number;
  quantity_tonnes: number;
  start_date: string;
  end_date: string;
}

export type StorageBookingCreatePayload = StorageQuotePayload & { notes: string };

export function listLogisticsCrops(): Promise<LogisticsCrop[]> {
  return api<LogisticsCrop[]>("/catalog/crops");
}

export function listStorageFacilities(filters: StorageFacilityFilters = {}): Promise<Paginated<StorageFacility>> {
  return api<Paginated<StorageFacility>>(`/storage/facilities${qs({ ...filters })}`);
}

export function createStorageFacility(payload: StorageFacilityCreatePayload): Promise<StorageFacility> {
  return api<StorageFacility>("/storage/facilities", { method: "POST", body: payload });
}

export function updateStorageFacility(id: number, payload: StorageFacilityUpdatePayload): Promise<StorageFacility> {
  return api<StorageFacility>(`/storage/facilities/${id}`, { method: "PATCH", body: payload });
}

export function deactivateStorageFacility(id: number): Promise<{ message: string; id: number }> {
  return api<{ message: string; id: number }>(`/storage/facilities/${id}`, { method: "DELETE" });
}

export function getStorageProviderOverview(): Promise<StorageProviderOverview> {
  return api<StorageProviderOverview>("/storage/provider/overview");
}

export function updateStorageProviderProfile(payload: StorageProviderProfileUpdatePayload): Promise<StorageProviderProfile> {
  return api<StorageProviderProfile>("/storage/provider/profile", { method: "PATCH", body: payload });
}

export function quoteStorage(payload: StorageQuotePayload): Promise<StorageQuote> {
  return api<StorageQuote>("/storage/quote", { method: "POST", body: payload });
}

export function createStorageBooking(payload: StorageBookingCreatePayload): Promise<StorageBooking> {
  return api<StorageBooking>("/storage/bookings", { method: "POST", body: payload });
}

export function listStorageBookings(options: { status?: string; page?: number; page_size?: number } = {}): Promise<Paginated<StorageBooking>> {
  return api<Paginated<StorageBooking>>(`/storage/bookings${qs({ ...options })}`);
}

export function updateStorageBookingStatus(
  id: number,
  action: StorageBookingActionName,
  note = "",
): Promise<StorageBooking> {
  return api<StorageBooking>(`/storage/bookings/${id}/status`, { method: "POST", body: { action, note } });
}

export type VehicleType = "truck" | "mini_truck" | "tempo" | "refrigerated_van" | "pickup";
export type TransportBookingStatus =
  | "requested"
  | "accepted"
  | "pickup_assigned"
  | "picked_up"
  | "in_transit"
  | "delivered"
  | "rejected"
  | "cancelled";
export type TransportBookingActionName = "accept" | "reject" | "assign_vehicle" | "pick_up" | "start_transit" | "deliver" | "cancel";

export interface Vehicle {
  id: number;
  provider_id: number;
  registration_number: string;
  vehicle_type: VehicleType;
  capacity_kg: number;
  refrigerated: boolean;
  is_available: boolean;
  driver_name: string;
  driver_phone: string;
  supported_produce_types: string[];
}

export interface TransportProvider {
  id: number;
  user_id: number;
  company_name: string;
  service_areas: string[];
  base_rate_per_km: number;
  min_charge: number;
  is_active: boolean;
  is_verified: boolean;
  is_demo: boolean;
  contact_name: string;
  contact_phone: string;
  vehicle_count: number;
  available_vehicle_count: number;
  max_capacity_kg: number;
  vehicles: Vehicle[];
}

export interface TransportEvent {
  id: number | null;
  status: TransportBookingStatus;
  note: string;
  actor: string;
  created_at: string | null;
}

export interface TransportBooking {
  id: number;
  provider_id: number;
  provider: { company_name: string; base_rate_per_km: number; min_charge: number } | null;
  vehicle_id: number | null;
  vehicle: Vehicle | null;
  order_id: number | null;
  requester_id: number;
  requester: { full_name: string; phone: string } | null;
  pickup_location: string;
  drop_location: string;
  distance_km: number;
  scheduled_date: string | null;
  cargo_description: string;
  weight_kg: number;
  estimated_cost: number;
  status: TransportBookingStatus;
  tracking_note: string;
  is_demo: boolean;
  created_at: string | null;
  updated_at: string | null;
  events?: TransportEvent[];
  tracking_disclaimer: string;
}

export interface TransportTracking {
  booking_id: number;
  status: TransportBookingStatus;
  vehicle: Vehicle | null;
  events: TransportEvent[];
  tracking_note: string;
  disclaimer: string;
  order_id: number | null;
}

export interface TransportProviderOverview {
  provider: TransportProvider;
  vehicles: Vehicle[];
  recent_bookings: TransportBooking[];
  summary: {
    vehicles: number;
    available_vehicles: number;
    refrigerated_vehicles: number;
    bookings: number;
    pending_requests: number;
    accepted_bookings: number;
    assigned_bookings: number;
    in_transit_bookings: number;
    delivered_bookings: number;
    cancelled_bookings: number;
    demo_bookings: number;
    delivered_value: number;
  };
  note: string;
}

export interface TransportEstimate {
  cost: {
    distance_km: number;
    base_rate_per_km: number;
    min_charge: number;
    variable_cost: number;
    estimated_cost: number;
    pricing_rule: string;
    note: string;
  };
  eligible_vehicles: Vehicle[];
  note: string;
}

export interface TransportProviderFilters {
  q?: string;
  service_area?: string;
  vehicle_type?: VehicleType | "";
  refrigerated?: boolean | "";
  min_capacity_kg?: number | "";
  sort?: "price" | "capacity" | "verified";
  page?: number;
  page_size?: number;
}

export interface TransportProviderProfileUpdatePayload {
  company_name?: string;
  service_areas?: string[];
  base_rate_per_km?: number;
  min_charge?: number;
}

export interface VehicleCreatePayload {
  registration_number: string;
  vehicle_type: VehicleType;
  capacity_kg: number;
  refrigerated: boolean;
  driver_name: string;
  driver_phone: string;
  supported_produce_types: string[];
}

export type VehicleUpdatePayload = Partial<VehicleCreatePayload> & { is_available?: boolean };

export interface TransportEstimatePayload {
  provider_id: number;
  distance_km: number;
  weight_kg: number;
}

export interface TransportBookingCreatePayload extends TransportEstimatePayload {
  vehicle_id?: number | null;
  pickup_location: string;
  drop_location: string;
  scheduled_date?: string | null;
  cargo_description: string;
}

export function listTransportProviders(filters: TransportProviderFilters = {}): Promise<Paginated<TransportProvider>> {
  return api<Paginated<TransportProvider>>(`/transport/providers${qs({ ...filters })}`);
}

export function estimateTransport(payload: TransportEstimatePayload): Promise<TransportEstimate> {
  return api<TransportEstimate>("/transport/estimate", { method: "POST", body: payload });
}

export function createTransportBooking(payload: TransportBookingCreatePayload): Promise<TransportBooking> {
  return api<TransportBooking>("/transport/bookings", { method: "POST", body: payload });
}

export function listTransportBookings(options: { status?: string; page?: number; page_size?: number } = {}): Promise<Paginated<TransportBooking>> {
  return api<Paginated<TransportBooking>>(`/transport/bookings${qs({ ...options })}`);
}

export function getTransportTracking(id: number): Promise<TransportTracking> {
  return api<TransportTracking>(`/transport/bookings/${id}/tracking`);
}

export function updateTransportBookingStatus(
  id: number,
  action: TransportBookingActionName,
  options: { vehicle_id?: number | null; note?: string } = {},
): Promise<TransportBooking> {
  return api<TransportBooking>(`/transport/bookings/${id}/status`, {
    method: "POST",
    body: { action, vehicle_id: options.vehicle_id ?? null, note: options.note ?? "" },
  });
}

export function getTransportProviderOverview(): Promise<TransportProviderOverview> {
  return api<TransportProviderOverview>("/transport/provider/overview");
}

export function updateTransportProviderProfile(payload: TransportProviderProfileUpdatePayload): Promise<TransportProvider> {
  return api<TransportProvider>("/transport/provider/profile", { method: "PATCH", body: payload });
}

export function createVehicle(payload: VehicleCreatePayload): Promise<Vehicle> {
  return api<Vehicle>("/transport/provider/vehicles", { method: "POST", body: payload });
}

export function updateVehicle(id: number, payload: VehicleUpdatePayload): Promise<Vehicle> {
  return api<Vehicle>(`/transport/provider/vehicles/${id}`, { method: "PATCH", body: payload });
}

export function deleteVehicle(id: number): Promise<{ message: string; id: number }> {
  return api<{ message: string; id: number }>(`/transport/provider/vehicles/${id}`, { method: "DELETE" });
}
