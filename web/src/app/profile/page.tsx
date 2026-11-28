import type { Metadata } from "next";
import { ProfileView } from "@/components/ProfileView";
import { PageHeader } from "@/components/ui";

export const metadata: Metadata = { title: "Profile" };

export default function ProfilePage() {
  return (
    <>
      <PageHeader
        eyebrow="Profile"
        title="Your preferences"
        description="There are no accounts. These settings are kept in this browser; your state is sent only when you ask for suggestions near you."
      />
      <ProfileView />
    </>
  );
}
