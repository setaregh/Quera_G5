import { createRoot } from "react-dom/client";
import "@fontsource/vazirmatn/arabic-400.css";
import "@fontsource/vazirmatn/arabic-700.css";
import "./design-system/tailwind.css";
import { App } from "./app/App";
createRoot(document.getElementById("root")!).render(<App />);
