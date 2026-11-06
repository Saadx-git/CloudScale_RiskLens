import { Navigate, Route, Routes } from "react-router-dom";
import Layout from "./components/Layout";
import Admin from "./pages/Admin";
import Alerts from "./pages/Alerts";
import Backtest from "./pages/Backtest";
import Callback from "./pages/Callback";
import Dashboard from "./pages/Dashboard";
import Forecast from "./pages/Forecast";
import Holdings from "./pages/Holdings";
import Landing from "./pages/Landing";
import Portfolios from "./pages/Portfolios";
import Report from "./pages/Report";
import Stress from "./pages/Stress";

export default function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route path="/" element={<Landing />} />
        <Route path="/callback" element={<Callback />} />
        <Route path="/portfolios" element={<Portfolios />} />
        <Route path="/portfolios/:id" element={<Dashboard />} />
        <Route path="/portfolios/:id/holdings" element={<Holdings />} />
        <Route path="/portfolios/:id/stress" element={<Stress />} />
        <Route path="/portfolios/:id/forecast" element={<Forecast />} />
        <Route path="/portfolios/:id/report" element={<Report />} />
        <Route path="/portfolios/:id/alerts" element={<Alerts />} />
        <Route path="/backtest" element={<Backtest />} />
        <Route path="/admin" element={<Admin />} />
        <Route path="*" element={<Navigate to="/" />} />
      </Route>
    </Routes>
  );
}
