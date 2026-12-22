import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import "../../../packages/ui/base.css";
import { Athlete } from "./Athlete";
import "./athlete.css";

const root = document.getElementById("root");
if (!root) throw new Error("Missing root element");

createRoot(root).render(
  <StrictMode>
    <Athlete />
  </StrictMode>,
);
