import ProductApp from "./app/product_app.jsx";
import RouteTesterPage from "./dev/route_tester_page.jsx";
import "./styles/theme.css";

function App() {
  const query = new URLSearchParams(window.location.search);
  const isRouteTester = query.get("dev") === "routes";

  return isRouteTester ? <RouteTesterPage /> : <ProductApp />;
}

export default App;
