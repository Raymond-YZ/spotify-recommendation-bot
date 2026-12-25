import "@fontsource-variable/newsreader/opsz.css";
import "./styles/base.css";
import "./styles/sentence.css";
import "./styles/slope.css";
import "./styles/playlist.css";
import "./styles/night.css";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { App } from "./App";

const root = document.getElementById("root");
if (!root) throw new Error("index.html is missing its #root element");

createRoot(root).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
