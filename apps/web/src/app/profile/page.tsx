import { ProfileForm } from "@/components/profile-form";
import { PageHeading } from "@/components/page-heading";
export default function ProfilePage() {
  return (
    <div className="page-content profile-edit-page">
      <PageHeading
        title="Developer profile"
        description="Your skills, interests and contribution preferences guide every search. No resume or personal details needed."
      />
      <ProfileForm expanded />
    </div>
  );
}
