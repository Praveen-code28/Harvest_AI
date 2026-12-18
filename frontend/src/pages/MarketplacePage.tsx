import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import ListingCard from "../components/ListingCard";
import { EmptyState, ErrorBanner, Spinner } from "../components/ui";
import { api, errorMessage, qs } from "../lib/api";
import type { Crop, Listing, Paginated } from "../types";

export default function MarketplacePage() {
  const [qInput, setQInput] = useState("");
  const [q, setQ] = useState("");
  const [cropId, setCropId] = useState("");
  const [maxPrice, setMaxPrice] = useState("");
  const [district, setDistrict] = useState("");
  const [surplusOnly, setSurplusOnly] = useState(false);
  const [sort, setSort] = useState("newest");
  const [page, setPage] = useState(1);

  const [crops, setCrops] = useState<Crop[]>([]);
  const [data, setData] = useState<Paginated<Listing> | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    api<Crop[]>("/catalog/crops")
      .then(setCrops)
      .catch(() => undefined);
  }, []);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      setQ(qInput.trim());
      setPage(1);
    }, 350);
    return () => window.clearTimeout(timer);
  }, [qInput]);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError("");
    api<Paginated<Listing>>(
      `/listings${qs({
        q,
        crop_id: cropId || undefined,
        max_price: maxPrice || undefined,
        district,
        surplus: surplusOnly ? "true" : undefined,
        sort,
        page,
        page_size: 12,
        status: "available",
      })}`,
    )
      .then((res) => {
        if (!cancelled) setData(res);
      })
      .catch((err) => {
        if (!cancelled) setError(errorMessage(err));
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [q, cropId, maxPrice, district, surplusOnly, sort, page, reloadKey]);

  const activeFilters = useMemo(
    () => [q, cropId, maxPrice, district, surplusOnly ? "surplus" : ""].filter(Boolean).length,
    [q, cropId, maxPrice, district, surplusOnly],
  );

  function clearFilters() {
    setQInput("");
    setQ("");
    setCropId("");
    setMaxPrice("");
    setDistrict("");
    setSurplusOnly(false);
    setSort("newest");
    setPage(1);
  }

  function changePage(next: number) {
    setPage(next);
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  return (
    <div className="mx-auto max-w-7xl px-4 py-10 sm:px-6 lg:px-8">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <p className="text-xs font-bold uppercase tracking-[0.18em] text-forest-600">Marketplace</p>
          <h1 className="mt-1 text-3xl text-forest-950 sm:text-4xl">Fresh produce, ready to move</h1>
          <p className="mt-2 max-w-2xl text-sm text-stone-600">
            Browse available lots from farmers. Filter by crop, price, location or surplus status, then send a purchase request.
          </p>
        </div>
        <Link to="/surplus" className="btn-amber w-fit">
          View urgent surplus board →
        </Link>
      </div>

      {/* Filters */}
      <div className="card mt-8 p-4 sm:p-5">
        <div className="grid gap-3 md:grid-cols-2 lg:grid-cols-12">
          <div className="lg:col-span-4">
            <label className="label" htmlFor="f-q">
              Search
            </label>
            <input
              id="f-q"
              className="input"
              placeholder="Crop, title, village or district…"
              value={qInput}
              onChange={(e) => setQInput(e.target.value)}
            />
          </div>
          <div className="lg:col-span-2">
            <label className="label" htmlFor="f-crop">
              Crop
            </label>
            <select
              id="f-crop"
              className="input"
              value={cropId}
              onChange={(e) => {
                setCropId(e.target.value);
                setPage(1);
              }}
            >
              <option value="">All crops</option>
              {crops.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name}
                </option>
              ))}
            </select>
          </div>
          <div className="lg:col-span-2">
            <label className="label" htmlFor="f-price">
              Max price (₹/unit)
            </label>
            <input
              id="f-price"
              type="number"
              min={0}
              className="input"
              placeholder="Any"
              value={maxPrice}
              onChange={(e) => {
                setMaxPrice(e.target.value);
                setPage(1);
              }}
            />
          </div>
          <div className="lg:col-span-2">
            <label className="label" htmlFor="f-district">
              District
            </label>
            <input
              id="f-district"
              className="input"
              placeholder="e.g. Thanjavur"
              value={district}
              onChange={(e) => {
                setDistrict(e.target.value);
                setPage(1);
              }}
            />
          </div>
          <div className="lg:col-span-2">
            <label className="label" htmlFor="f-sort">
              Sort by
            </label>
            <select
              id="f-sort"
              className="input"
              value={sort}
              onChange={(e) => {
                setSort(e.target.value);
                setPage(1);
              }}
            >
              <option value="newest">Newest first</option>
              <option value="price_asc">Price: low to high</option>
              <option value="price_desc">Price: high to low</option>
              <option value="quantity">Largest quantity</option>
            </select>
          </div>
        </div>
        <div className="mt-3 flex flex-wrap items-center justify-between gap-3 border-t border-stone-100 pt-3">
          <label className="inline-flex cursor-pointer items-center gap-2 text-sm text-stone-700">
            <input
              type="checkbox"
              className="h-4 w-4 rounded border-stone-300 accent-forest-700"
              checked={surplusOnly}
              onChange={(e) => {
                setSurplusOnly(e.target.checked);
                setPage(1);
              }}
            />
            Surplus lots only
          </label>
          <div className="flex items-center gap-3">
            {activeFilters > 0 && (
              <button type="button" className="text-xs font-semibold text-forest-700 underline decoration-forest-300 underline-offset-4" onClick={clearFilters}>
                Clear {activeFilters} filter{activeFilters > 1 ? "s" : ""}
              </button>
            )}
            {data && !loading && (
              <span className="text-sm text-stone-500" aria-live="polite">
                {data.total} lot{data.total === 1 ? "" : "s"} found
              </span>
            )}
          </div>
        </div>
      </div>

      {/* Results */}
      <div className="mt-8">
        {loading && <Spinner label="Loading produce lots…" />}
        {!loading && error && <ErrorBanner message={error} onRetry={() => setReloadKey((k) => k + 1)} />}
        {!loading && !error && data && data.items.length === 0 && (
          <EmptyState
            title="No lots match these filters"
            hint="Try widening the search: clear filters, raise the maximum price, or search another district."
            action={
              activeFilters > 0 ? (
                <button type="button" className="btn-secondary" onClick={clearFilters}>
                  Clear all filters
                </button>
              ) : undefined
            }
          />
        )}
        {!loading && !error && data && data.items.length > 0 && (
          <>
            <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
              {data.items.map((listing) => (
                <ListingCard key={listing.id} listing={listing} />
              ))}
            </div>
            {data.pages > 1 && (
              <nav className="mt-10 flex items-center justify-center gap-2" aria-label="Pagination">
                <button type="button" className="btn-secondary !px-3 !py-1.5 text-xs" disabled={page <= 1} onClick={() => changePage(page - 1)}>
                  ← Previous
                </button>
                <span className="px-2 text-sm text-stone-600">
                  Page {data.page} of {data.pages}
                </span>
                <button type="button" className="btn-secondary !px-3 !py-1.5 text-xs" disabled={page >= data.pages} onClick={() => changePage(page + 1)}>
                  Next →
                </button>
              </nav>
            )}
          </>
        )}
      </div>
    </div>
  );
}
