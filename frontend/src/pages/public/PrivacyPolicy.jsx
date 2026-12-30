import React from 'react';
import Footer from '../../components/Footer';
import { motion } from 'framer-motion';
import { Shield } from 'lucide-react';

const LAST_UPDATED = 'December 31, 2026';

export default function PrivacyPolicy() {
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
                            <Shield className="w-8 h-8 text-indigo-400" />
                        </div>
                        <div>
                            <h1 className="text-4xl font-bold text-white tracking-tight">Privacy Policy</h1>
                            <p className="text-slate-400 mt-2">Last updated: {LAST_UPDATED}</p>
                        </div>
                    </div>

                    <div className="prose prose-invert prose-slate max-w-none space-y-6 text-slate-300">
                        <section className="space-y-4">
                            <h2 className="text-2xl font-semibold text-white">1. Overview</h2>
                            <p>
                                This page explains what information Event Hub collects and which services
                                it uses to run the platform.
                            </p>
                        </section>

                        <section className="space-y-4">
                            <h2 className="text-2xl font-semibold text-white">2. Information Event Hub Collects</h2>
                            <ul className="list-disc pl-6 space-y-2 text-slate-300">
                                <li><strong className="text-white">Account &amp; Identity:</strong> name, email address, role, profile photo, and Google/Firebase user ID.</li>
                                <li><strong className="text-white">Student &amp; College Profile:</strong> college affiliation (or manually entered college name), roll number, department, year of study, semester, phone number, and volunteer points/badges.</li>
                                <li><strong className="text-white">Events, Clubs &amp; Teams:</strong> club memberships, event registrations, team names and member invites, notifications, feedback ratings/comments, and uploaded event or club photos.</li>
                                <li><strong className="text-white">Manual Payment Proofs:</strong> for paid events, uploaded payment screenshots and transaction reference numbers. Payment screenshots are stored privately and served only to authorized reviewers and the submitting participant.</li>
                                <li><strong className="text-white">Technical &amp; Operational Logs:</strong> request ID, HTTP method, route path, status code, duration, and IP-based rate-limit counters. Crash reports record the error message, stack preview, route, and app version without personal data.</li>
                            </ul>
                        </section>

                        <section className="space-y-4">
                            <h2 className="text-2xl font-semibold text-white">3. Services Used to Operate Event Hub</h2>
                            <ul className="list-disc pl-6 space-y-2 text-slate-300">
                                <li><strong className="text-white">Google Firebase Authentication:</strong> handles sign-in, password resets, and ID token issuance so account passwords are not stored in our application database.</li>
                                <li><strong className="text-white">Firebase Hosting:</strong> hosts and delivers the web frontend.</li>
                                <li><strong className="text-white">Render:</strong> hosts the Flask backend API.</li>
                                <li><strong className="text-white">Neon (PostgreSQL):</strong> stores application database records.</li>
                                <li><strong className="text-white">Cloudinary:</strong> stores uploaded images and authenticated private payment proofs when configured.</li>
                                <li><strong className="text-white">Google Gemini:</strong> used only by the Platform Admin analytics query tool for read-only aggregate questions.</li>
                            </ul>
                        </section>

                        <section className="space-y-4">
                            <h2 className="text-2xl font-semibold text-white">4. Browser Storage</h2>
                            <p>
                                Event Hub uses browser <code className="text-indigo-300">localStorage</code> and{' '}
                                <code className="text-indigo-300">sessionStorage</code> for functional behavior:
                                theme preference, cookie banner acknowledgement, temporary non-sensitive form drafts
                                saved on idle logout, scroll position on back navigation, and chunk-reload loop protection.
                                Firebase Authentication also stores session state in the browser to keep you signed in.
                            </p>
                        </section>

                        <section className="space-y-4">
                            <h2 className="text-2xl font-semibold text-white">5. How Information Is Used</h2>
                            <ul className="list-disc pl-6 space-y-2 text-slate-300">
                                <li>To sign you in and enforce role-based access for students, club coordinators, college admins, and platform admins.</li>
                                <li>To display colleges, clubs, and events, manage registrations and teams, and verify manual payment proofs.</li>
                                <li>To protect routes with rate limits, structured logging, and crash reporting.</li>
                            </ul>
                        </section>

                        <div className="mt-12 p-6 bg-slate-800/50 rounded-2xl border border-white/5">
                            <p className="text-sm text-slate-300">
                                Questions about your account or data? Please contact the Platform Administrator.
                            </p>
                        </div>
                    </div>
                </motion.div>
            </main>

            <Footer />
        </div>
    );
}
