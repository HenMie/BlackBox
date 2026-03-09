import { redirect } from "next/navigation";

export default function UserProfilesRedirectPage() {
  redirect("/settings?panel=profile");
}
