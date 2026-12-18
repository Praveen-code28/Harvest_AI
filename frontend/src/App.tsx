import { Route, Routes } from "react-router-dom";
import Layout from "./components/Layout";
import Protected from "./components/Protected";
import AdminDashboard from "./pages/AdminDashboard";
import BuyerDashboard from "./pages/BuyerDashboard";
import FarmerDashboard from "./pages/FarmerDashboard";
import HomePage from "./pages/HomePage";
import IntelligencePage from "./pages/IntelligencePage";
import ListingDetailPage from "./pages/ListingDetailPage";
import LoginPage from "./pages/LoginPage";
import MarketplacePage from "./pages/MarketplacePage";
import MatchesPage from "./pages/MatchesPage";
import NewListingPage from "./pages/NewListingPage";
import NotFoundPage from "./pages/NotFoundPage";
import RegisterPage from "./pages/RegisterPage";
import SurplusPage from "./pages/SurplusPage";
import { BUYER_ROLES, SELLER_ROLES } from "./types";

export default function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route path="/" element={<HomePage />} />
        <Route path="/login" element={<LoginPage />} />
        <Route path="/register" element={<RegisterPage />} />
        <Route path="/marketplace" element={<MarketplacePage />} />
        <Route path="/marketplace/:id" element={<ListingDetailPage />} />
        <Route path="/surplus" element={<SurplusPage />} />
        <Route path="/intelligence" element={<IntelligencePage />} />

        <Route
          path="/farmer"
          element={
            <Protected roles={SELLER_ROLES}>
              <FarmerDashboard />
            </Protected>
          }
        />
        <Route
          path="/farmer/listings/new"
          element={
            <Protected roles={SELLER_ROLES}>
              <NewListingPage />
            </Protected>
          }
        />
        <Route
          path="/farmer/listings/:id/matches"
          element={
            <Protected roles={SELLER_ROLES}>
              <MatchesPage />
            </Protected>
          }
        />
        <Route
          path="/buyer"
          element={
            <Protected roles={BUYER_ROLES}>
              <BuyerDashboard />
            </Protected>
          }
        />

        <Route
          path="/admin"
          element={
            <Protected roles={["admin"]}>
              <AdminDashboard />
            </Protected>
          }
        />

        <Route path="*" element={<NotFoundPage />} />
      </Route>
    </Routes>
  );
}
