import React from 'react';
import Footer from '../../components/Footer';
import { motion } from 'framer-motion';
import { FileText } from 'lucide-react';

const LAST_UPDATED = 'December 31, 2026';

export default function TermsOfService() {
    return (
        <div className="min-h-screen bg-[#020617] text-slate-200 flex flex-col">
            <main className="flex-1 max-w-4xl mx-auto px-6 py-24 w-full">
                <motion.div
                    initial={{ opacity: 0, y: 20 }}
                    animate={{ opacity: 1, y: 0 }}
                    className="space-y-8"
                >
                    <div className="flex items-center gap-4 border-b border-white/10 pb-8">
                        <div className="p-4 bg-indigo-500/20 rounded-2xl">
                            <FileText className="w-8 h-8 text-indigo-400" />
                        </div>
                        <div>
                            <h1 className="text-4xl font-bold text-white tracking-tight">Terms of Service</h1>
                            <p className="text-slate-400 mt-2">Last updated: {LAST_UPDATED}</p>
                        </div>
                    </div>

                    <div className="prose prose-invert prose-slate max-w-none space-y-6 text-slate-300">
                        <section className="space-y-4">
                            <h2 className="text-2xl font-semibold text-white">1. Using Event Hub</h2>
                            <p>
                                By creating an account or using Event Hub, you agree to follow these terms and
                                provide accurate account, college, and registration details.
                            </p>
                        </section>

                        <section className="space-y-4">
                            <h2 className="text-2xl font-semibold text-white">2. Accounts &amp; College Approval</h2>
                            <ul className="list-disc pl-6 space-y-2 text-slate-300">
                                <li>Sign-in is handled through Google Firebase Authentication. You are responsible for activity on your account.</li>
                                <li>College applications remain pending until reviewed by the Platform Administrator.</li>
                                <li>When a college is PENDING, REJECTED, or SUSPENDED, its college admin and club coordinators cannot access dashboards or perform management actions, though they may browse public pages (Home, Colleges, Events).</li>
                                <li>Accounts may be deactivated for policy or access reasons by the Platform Administrator.</li>
                            </ul>
                        </section>

                        <section className="space-y-4">
                            <h2 className="text-2xl font-semibold text-white">3. Event Registrations &amp; Manual Payments</h2>
                            <p>
                                Event Hub lists college and club events and records registrations and team invites.
                                For paid events, payments are sent directly between the participant and the organizer
                                via external UPI apps. Participants upload a payment screenshot and transaction
                                reference number for manual verification by the organizer.
                            </p>
                        </section>

                        <section className="space-y-4">
                            <h2 className="text-2xl font-semibold text-white">4. Uploaded Content</h2>
                            <p>
                                Only upload images and information you have the right to share (PNG, JPG, GIF, or WEBP,
                                up to 5 MB per file). Do not upload abusive, illegal, or misleading material.
                            </p>
                        </section>

                        <section className="space-y-4">
                            <h2 className="text-2xl font-semibold text-white">5. Changes &amp; Availability</h2>
                            <p>
                                Features and these terms may be updated as the platform evolves. When updated, the
                                “Last updated” date at the top of this page will change.
                            </p>
                        </section>

                        <div className="mt-12 p-6 bg-slate-800/50 rounded-2xl border border-white/5">
                            <p className="text-sm text-slate-300">
                                If you have questions about these terms, please contact the Platform Administrator.
                            </p>
                        </div>
                    </div>
                </motion.div>
            </main>

            <Footer />
        </div>
    );
}
