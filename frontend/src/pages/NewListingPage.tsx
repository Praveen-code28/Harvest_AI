import { useEffect, useMemo, useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { ErrorBanner, PageHeader, Spinner } from "../components/ui";
import { useAuth } from "../context/AuthContext";
import { api, errorMessage } from "../lib/api";
import { inr } from "../lib/format";
import type { Crop, Listing } from "../types";

function todayIso(): string {
  const d = new Date();
  const tz = d.getTimezoneOffset() * 60000;
  return new Date(d.getTime() - tz).toISOString().slice(0, 10);
}

export default function NewListingPage() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const today = useMemo(() => todayIso(), []);
  const profile = user?.farmer_profile ?? null;

  const [crops, setCrops] = useState<Crop[]>([]);
  const [cropsLoading, setCropsLoading] = useState(true);
  const [cropsError, setCropsError] = useState("");

  const [cropId, setCropId] = useState("");
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [quantity, setQuantity] = useState("");
  const [unit, setUnit] = useState("kg");
  const [grade, setGrade] = useState("A");
  const [harvestDate, setHarvestDate] = useState(today);
  const [price, setPrice] = useState("");
  const [minOrder, setMinOrder] = useState("10");
  const [village, setVillage] = useState(profile?.village ?? "");
  const [district, setDistrict] = useState(profile?.district ?? "");
  const [stateName, setStateName] = useState(profile?.state ?? "Tamil Nadu");
  const [organic, setOrganic] = useState("no");
  const [surplus, setSurplus] = useState(false);
  const [imageUrl, setImageUrl] = useState("");

  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    let cancelled = false;
    api<Crop[]>("/catalog/crops")
      .then((data) => {
        if (cancelled) return;
        setCrops(data);
        const tomato = data.find((c) => c.name.toLowerCase() === "tomato");
        if (tomato) {
          setCropId(String(tomato.id));
          setUnit(tomato.unit || "kg");
        } else if (data.length > 0) {
          setCropId(String(data[0].id));
          setUnit(data[0].unit || "kg");
        }
      })
      .catch((err) => {
        if (!cancelled) setCropsError(errorMessage(err));
      })
      .finally(() => {
        if (!cancelled) setCropsLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const selectedCrop = crops.find((c) => String(c.id) === cropId) ?? null;

  function handleCropChange(nextId: string) {
    setCropId(nextId);
    const crop = crops.find((c) => String(c.id) === nextId);
    if (crop) setUnit(crop.unit || "kg");
  }

  async function submit(e: FormEvent) {
    e.preventDefault();
    setError("");
    const qty = Number(quantity);
    const askPrice = Number(price);
    const minQty = Number(minOrder);
    if (!cropId) {
      setError("Select a crop for this lot.");
      return;
    }
    if (!Number.isFinite(qty) || qty <= 0) {
      setError("Available quantity must be greater than 0.");
      return;
    }
    if (!Number.isFinite(askPrice) || askPrice <= 0) {
      setError("Asking price must be greater than 0.");
      return;
    }
    if (!Number.isFinite(minQty) || minQty <= 0) {
      setError("Minimum order quantity must be greater than 0.");
      return;
    }
    if (minQty > qty) {
      setError("Minimum order quantity cannot exceed the available quantity.");
      return;
    }
    if (harvestDate && harvestDate > today) {
      setError("Harvest date cannot be in the future.");
      return;
    }

    setBusy(true);
    try {
      const created = await api<Listing>("/listings", {
        method: "POST",
        body: {
          crop_id: Number(cropId),
          title: title.trim(),
          description: description.trim(),
          quantity_available: qty,
          unit,
          quality_grade: grade,
          harvest_date: harvestDate || null,
          expected_price: askPrice,
          min_order_quantity: minQty,
          village: village.trim(),
          district: district.trim(),
          state: stateName.trim(),
          is_organic: organic,
          is_surplus: surplus,
          primary_image_url: imageUrl.trim(),
        },
      });
      navigate("/farmer", {
        replace: true,
        state: { flash: `Listing “${created.title}” published and is now visible in the marketplace.` },
      });
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="mx-auto max-w-4xl px-4 py-8 sm:px-6 lg:px-8">
      <Link to="/farmer" className="text-sm font-semibold text-forest-700 hover:underline">
        ← Back to farmer dashboard
      </Link>

      <div className="mt-4">
        <PageHeader
          eyebrow="New listing"
          title="List a produce lot"
          subtitle="Record what you have, how much, its quality, where it is and what you are asking. Buyers can then discover it and send purchase requests."
        />
      </div>

      {cropsLoading ? (
        <Spinner label="Loading crops…" />
      ) : cropsError ? (
        <ErrorBanner message={cropsError} />
      ) : (
        <form onSubmit={submit} className="card space-y-6 p-6 sm:p-8" noValidate>
          <fieldset className="grid gap-4 sm:grid-cols-2">
            <legend className="mb-1 text-sm font-bold text-forest-900">Produce details</legend>
            <div>
              <label className="label" htmlFor="listing-crop">
                Crop
              </label>
              <select id="listing-crop" className="input" required value={cropId} onChange={(e) => handleCropChange(e.target.value)}>
                <option value="" disabled>
                  Select a crop
                </option>
                {crops.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name} ({c.category}){c.local_names?.ta ? ` — ${c.local_names.ta}` : ""}
                  </option>
                ))}
              </select>
              {selectedCrop && (
                <p className="mt-1 text-xs text-stone-500">
                  {selectedCrop.is_perishable
                    ? `Perishable · about ${selectedCrop.shelf_life_days} days shelf life`
                    : `Storable · about ${selectedCrop.shelf_life_days} days shelf life`}
                  {selectedCrop.default_storage_type ? ` · typical storage: ${selectedCrop.default_storage_type}` : ""}
                </p>
              )}
            </div>
            <div>
              <label className="label" htmlFor="listing-title">
                Listing title
              </label>
              <input
                id="listing-title"
                className="input"
                required
                minLength={3}
                maxLength={200}
                placeholder="e.g. Fresh Thanjavur tomatoes — Grade A"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
              />
            </div>
            <div className="sm:col-span-2">
              <label className="label" htmlFor="listing-description">
                Description (optional)
              </label>
              <textarea
                id="listing-description"
                className="input min-h-20"
                placeholder="Variety, grading notes, how it was stored, pickup arrangements…"
                value={description}
                onChange={(e) => setDescription(e.target.value)}
              />
            </div>
          </fieldset>

          <fieldset className="grid gap-4 border-t border-stone-100 pt-6 sm:grid-cols-3">
            <legend className="mb-1 text-sm font-bold text-forest-900">Quantity, quality and price</legend>
            <div>
              <label className="label" htmlFor="listing-quantity">
                Quantity available
              </label>
              <div className="flex gap-2">
                <input
                  id="listing-quantity"
                  type="number"
                  className="input"
                  required
                  min={0.01}
                  step="any"
                  placeholder="e.g. 800"
                  value={quantity}
                  onChange={(e) => setQuantity(e.target.value)}
                />
                <input
                  aria-label="Unit"
                  className="input !w-24"
                  value={unit}
                  onChange={(e) => setUnit(e.target.value)}
                />
              </div>
            </div>
            <div>
              <label className="label" htmlFor="listing-grade">
                Quality grade
              </label>
              <select id="listing-grade" className="input" value={grade} onChange={(e) => setGrade(e.target.value)}>
                <option value="A">Grade A — premium</option>
                <option value="B">Grade B — standard</option>
                <option value="C">Grade C — processing / quick sale</option>
              </select>
            </div>
            <div>
              <label className="label" htmlFor="listing-harvest-date">
                Harvest date
              </label>
              <input
                id="listing-harvest-date"
                type="date"
                className="input"
                max={today}
                value={harvestDate}
                onChange={(e) => setHarvestDate(e.target.value)}
              />
              <p className="mt-1 text-xs text-stone-500">Cannot be in the future.</p>
            </div>
            <div>
              <label className="label" htmlFor="listing-price">
                Asking price (₹ per {unit || "unit"})
              </label>
              <input
                id="listing-price"
                type="number"
                className="input"
                required
                min={0.01}
                step="0.01"
                placeholder="e.g. 24"
                value={price}
                onChange={(e) => setPrice(e.target.value)}
              />
              <p className="mt-1 text-xs text-stone-500">
                {price && Number(price) > 0 ? `Asking ${inr(Number(price), 2)}/${unit || "unit"}.` : "You can negotiate in the request response."}
              </p>
            </div>
            <div>
              <label className="label" htmlFor="listing-min-order">
                Minimum order quantity ({unit || "unit"})
              </label>
              <input
                id="listing-min-order"
                type="number"
                className="input"
                required
                min={0.01}
                step="any"
                value={minOrder}
                onChange={(e) => setMinOrder(e.target.value)}
              />
              <p className="mt-1 text-xs text-stone-500">Must not exceed the available quantity.</p>
            </div>
            <div>
              <label className="label" htmlFor="listing-organic">
                Grown organically?
              </label>
              <select id="listing-organic" className="input" value={organic} onChange={(e) => setOrganic(e.target.value)}>
                <option value="no">No / not certified</option>
                <option value="yes">Yes</option>
              </select>
            </div>
          </fieldset>

          <fieldset className="grid gap-4 border-t border-stone-100 pt-6 sm:grid-cols-3">
            <legend className="mb-1 text-sm font-bold text-forest-900">Pickup location</legend>
            <div>
              <label className="label" htmlFor="listing-village">
                Village / town
              </label>
              <input
                id="listing-village"
                className="input"
                placeholder="e.g. Thiruvaiyaru"
                value={village}
                onChange={(e) => setVillage(e.target.value)}
              />
            </div>
            <div>
              <label className="label" htmlFor="listing-district">
                District
              </label>
              <input
                id="listing-district"
                className="input"
                placeholder="e.g. Thanjavur"
                value={district}
                onChange={(e) => setDistrict(e.target.value)}
              />
            </div>
            <div>
              <label className="label" htmlFor="listing-state">
                State
              </label>
              <input id="listing-state" className="input" value={stateName} onChange={(e) => setStateName(e.target.value)} />
            </div>
            <div className="sm:col-span-2">
              <label className="label" htmlFor="listing-image-url">
                Image URL (optional)
              </label>
              <input
                id="listing-image-url"
                type="url"
                className="input"
                placeholder="https://…  (you can also upload images from the listing API)"
                value={imageUrl}
                onChange={(e) => setImageUrl(e.target.value)}
              />
              <p className="mt-1 text-xs text-stone-500">Leave blank to show a crop initial card instead. External URLs are not verified by HarvestAI.</p>
            </div>
            <div className="sm:col-span-3">
              <label className="flex cursor-pointer items-start gap-3 rounded-xl border border-amber-200 bg-amber-50/70 px-4 py-3 text-sm text-stone-700">
                <input
                  id="listing-surplus"
                  type="checkbox"
                  className="mt-0.5 h-4 w-4 rounded border-stone-300 accent-amber-600"
                  checked={surplus}
                  onChange={(e) => setSurplus(e.target.checked)}
                />
                <span>
                  <span className="block font-semibold text-amber-900">Flag as surplus / rescue lot</span>
                  <span className="block text-xs text-amber-900/80">
                    Highlights the lot on the marketplace surplus filter for buyers looking to rescue at-risk produce.
                  </span>
                </span>
              </label>
            </div>
          </fieldset>

          {error && <ErrorBanner message={error} />}

          <div className="flex flex-col-reverse gap-3 border-t border-stone-100 pt-6 sm:flex-row sm:items-center sm:justify-between">
            <p className="text-xs text-stone-500">
              Your listing is saved to the database as a live record (not demo data) and appears immediately on the marketplace.
            </p>
            <div className="flex flex-wrap gap-2">
              <Link to="/farmer" className="btn-secondary">
                Cancel
              </Link>
              <button type="submit" className="btn-primary" disabled={busy}>
                {busy ? "Publishing…" : "Publish listing"}
              </button>
            </div>
          </div>
        </form>
      )}
    </div>
  );
}
