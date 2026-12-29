import { ProfileForm } from "@/components/profile-form";
export default function ProfilePage() {
  return (
    <div className="page-content">
      <div className="page-heading">
        <div>
          <p className="eyebrow">YOUR CONTRIBUTION BRIEF</p>
          <h1>Developer profile</h1>
          <p>
            Set a scope that fits your skills, time and contribution
            constraints.
          </p>
        </div>
      </div>
      <ProfileForm expanded />
    </div>
  );
}
