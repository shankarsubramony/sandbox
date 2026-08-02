import React from "react";
import ReactDOM from "react-dom/client";
import { BrowserRouter, Route, Routes } from "react-router-dom";
import LoginPage from "./pages/LoginPage";
import QueuePage from "./pages/QueuePage";
import DetailPage from "./pages/DetailPage";
import "./styles.css";

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<LoginPage />} />
        <Route path="/queue" element={<QueuePage />} />
        <Route path="/review/:id" element={<DetailPage />} />
      </Routes>
    </BrowserRouter>
  </React.StrictMode>
);
