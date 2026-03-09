import { redirect } from "next/navigation";

export default function TokenSettingsRedirectPage() {
  redirect("/settings?panel=tokens");
}
