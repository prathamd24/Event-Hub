export const COLLEGE_STATUS_POLL_MS = 20000;

export function isCollegeStaffRole(role) {
    return role === 'COLLEGE_ADMIN' || role === 'CLUB_COORDINATOR';
}

export function isCollegeBlockedUser(user) {
    return Boolean(user && isCollegeStaffRole(user.role) && user.collegeBlocked);
}

export function getDashboardPathForRole(role) {
    if (role === 'PLATFORM_ADMIN') return '/platform-admin/dashboard';
    if (role === 'COLLEGE_ADMIN') return '/college-panel/dashboard';
    if (role === 'CLUB_COORDINATOR') return '/club/dashboard';
    return '/student/profile';
}

export function isStaffDashboardPath(pathname = '') {
    return pathname === '/college-panel'
        || pathname.startsWith('/college-panel/')
        || pathname === '/club'
        || pathname.startsWith('/club/');
}

/**
 * Pure redirect decision helper for blocked College Admin / Club Coordinator accounts.
 * Public pages (/, /colleges, /events, /search, /privacy, /terms, etc.) are never blocked.
 */
export function resolveCollegeRedirect({ pathname = '/', user }) {
    if (!user || !isCollegeStaffRole(user.role)) return null;

    if (user.collegeBlocked) {
        if (isStaffDashboardPath(pathname)) {
            return '/college-blocked';
        }
        return null;
    }

    // Approved again while sitting on the status page -> open dashboard automatically.
    if (pathname === '/college-blocked' && user.collegeStatus === 'APPROVED') {
        return getDashboardPathForRole(user.role);
    }

    return null;
}
