import { listItems } from "@/api/client";
import { ItemList } from "@/components/ItemList";

const load = () => listItems();

export function App() {
  return (
    <main>
      <h1>hack-infra-futuro</h1>
      <ItemList load={load} />
    </main>
  );
}
