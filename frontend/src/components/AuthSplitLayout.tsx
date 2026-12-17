import type { ReactNode } from 'react';

interface AuthSplitLayoutProps {
    brandEyebrow: string;
    brandTitle: string;
    brandHighlight: string;
    brandDescription: string;
    formEyebrow: string;
    formTitle: string;
    formDescription: string;
    children: ReactNode;
}

function AuthSplitLayout({
    brandEyebrow,
    brandTitle,
    brandHighlight,
    brandDescription,
    formEyebrow,
    formTitle,
    formDescription,
    children,
}: AuthSplitLayoutProps) {
    return (
        <div className="orvian-auth-page">
            <div className="orvian-auth-layout">
                <section className="orvian-brand-panel">
                    <div className="orvian-brand">
                        <div className="orvian-brand-icon">
                            <span>O</span>
                        </div>
                        <span>ORVIAN BANK</span>
                    </div>

                    <div className="orvian-brand-content">
                        <span className="orvian-eyebrow">{brandEyebrow}</span>
                        <h1>
                            {brandTitle}
                            <span>{brandHighlight}</span>
                        </h1>
                        <p>{brandDescription}</p>

                        <div className="orvian-visual" aria-hidden="true">
                            <div className="orvian-visual-glow"></div>
                            <div className="orvian-phone">
                                <div className="orvian-phone-top">
                                    <span>ORVIAN BANK</span>
                                    <span className="orvian-status-dot"></span>
                                </div>
                                <div className="orvian-balance-label">
                                    BANKING, MADE SIMPLE
                                </div>
                                <div className="orvian-balance">
                                    Your next step.
                                </div>
                                <div className="orvian-card">
                                    <div className="orvian-card-top">
                                        <span>ORVIAN BANK</span>
                                        <span>SECURE</span>
                                    </div>
                                    <div className="orvian-card-number">
                                        YOUR FINANCIAL JOURNEY
                                    </div>
                                    <div className="orvian-card-bottom">
                                        <span>BUILT AROUND YOU</span>
                                        <span>ORVIAN</span>
                                    </div>
                                </div>
                                <div className="orvian-phone-bottom">
                                    <span>Secure Banking</span>
                                    <span>Smarter Future</span>
                                </div>
                            </div>
                            <div className="orvian-floating-card">
                                <span className="orvian-floating-icon">✓</span>
                                <div>
                                    <strong>Your security matters</strong>
                                    <small>Protected at every step.</small>
                                </div>
                            </div>
                        </div>
                    </div>

                    <div className="orvian-brand-footer">
                        Secure Banking. Smarter Future.
                    </div>
                </section>

                <section className="orvian-form-panel">
                    <div className="orvian-login-card">
                        <div className="orvian-mobile-brand">
                            <div className="orvian-brand-icon">
                                <span>O</span>
                            </div>
                            <span>ORVIAN BANK</span>
                        </div>
                        <div className="orvian-form-heading">
                            <span className="orvian-eyebrow">{formEyebrow}</span>
                            <h2>{formTitle}</h2>
                            <p>{formDescription}</p>
                        </div>
                        {children}
                        <div className="orvian-form-footer">
                            © 2026 ORVIAN BANK. All rights reserved.
                        </div>
                    </div>
                </section>
            </div>
        </div>
    );
}

export default AuthSplitLayout;
