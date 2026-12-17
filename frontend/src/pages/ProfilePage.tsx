import './SettingPage.css';

interface ProfilePageProps {
    name: string;
    email: string;
    accessLabel: string;
    tenantId: number | null;
    branchName: string;
    onOpenSecurity: () => void;
}

function ProfilePage({
    name,
    email,
    accessLabel,
    tenantId,
    branchName,
    onOpenSecurity,
}: ProfilePageProps) {
    const initial = (name || email || '?').trim().charAt(0).toUpperCase();

    return (
        <section className="settings-page" aria-labelledby="profile-heading">
            <div className="settings-page-heading">
                <h2 id="profile-heading">Profile</h2>
                <p>Your personal account details and identity.</p>
            </div>

            <div className="settings-page-card settings-profile-card">
                <div className="settings-profile-hero">
                    <div className="settings-profile-avatar" aria-hidden="true">
                        {initial}
                    </div>
                    <div>
                        <strong className="settings-capitalize">{name}</strong>
                        <span>{email}</span>
                    </div>
                </div>

                <dl className="settings-detail-list">
                    <div><dt>Name</dt><dd className="settings-capitalize">{name}</dd></div>
                    <div><dt>Email</dt><dd>{email}</dd></div>
                    <div><dt>Access</dt><dd>{accessLabel}</dd></div>
                    <div><dt>Tenant</dt><dd>{tenantId ?? 'Not assigned'}</dd></div>
                    <div><dt>Branch</dt><dd>{branchName}</dd></div>
                </dl>

                <button
                    type="button"
                    className="settings-primary-button"
                    onClick={onOpenSecurity}
                >
                    Edit name, email or password
                </button>
            </div>
        </section>
    );
}

export default ProfilePage;
