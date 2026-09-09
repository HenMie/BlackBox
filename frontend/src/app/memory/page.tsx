import { AdminOnlyRedirect } from "@/components/admin-only-redirect";

export default function LegacyUserRoute() {
  return <AdminOnlyRedirect />;
}
