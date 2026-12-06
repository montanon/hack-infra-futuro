import { getHealth } from "@/api/client";
import { HealthStatus } from "@/components/HealthStatus";

const load = () => getHealth();

export function App() {
  return (
    <main>
      <h1>Citizen platform</h1>
      <HealthStatus load={load} />
    </main>
  );
}
