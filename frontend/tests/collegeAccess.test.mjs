import test from 'node:test';
import assert from 'node:assert/strict';
import {
    isCollegeBlockedUser,
    isStaffDashboardPath,
    getDashboardPathForRole,
    resolveCollegeRedirect,
} from '../src/utils/collegeAccess.js';

test('blocked CA and CC are redirected only from staff dashboards, never from public pages or /college-blocked', () => {
    const blockedCA = { role: 'COLLEGE_ADMIN', collegeBlocked: true, collegeStatus: 'SUSPENDED' };
    const blockedCC = { role: 'CLUB_COORDINATOR', collegeBlocked: true, collegeStatus: 'REJECTED' };

    assert.equal(isCollegeBlockedUser(blockedCA), true);
    assert.equal(isCollegeBlockedUser(blockedCC), true);

    assert.equal(resolveCollegeRedirect({ pathname: '/college-panel/dashboard', user: blockedCA }), '/college-blocked');
    assert.equal(resolveCollegeRedirect({ pathname: '/club/events', user: blockedCC }), '/college-blocked');

    // Public pages and /college-blocked must NEVER redirect
    for (const p of ['/', '/colleges', '/events', '/search', '/privacy', '/terms', '/college-blocked']) {
        assert.equal(resolveCollegeRedirect({ pathname: p, user: blockedCA }), null, p);
        assert.equal(resolveCollegeRedirect({ pathname: p, user: blockedCC }), null, p);
    }
});

test('approved CA and CC on /college-blocked redirect automatically to their dashboard', () => {
    const approvedCA = { role: 'COLLEGE_ADMIN', collegeBlocked: false, collegeStatus: 'APPROVED' };
    const approvedCC = { role: 'CLUB_COORDINATOR', collegeBlocked: false, collegeStatus: 'APPROVED' };

    assert.equal(resolveCollegeRedirect({ pathname: '/college-blocked', user: approvedCA }), '/college-panel/dashboard');
    assert.equal(resolveCollegeRedirect({ pathname: '/college-blocked', user: approvedCC }), '/club/dashboard');
    assert.equal(resolveCollegeRedirect({ pathname: '/', user: approvedCA }), null);
});

test('path and role helpers match expected routes', () => {
    assert.equal(isStaffDashboardPath('/college-panel'), true);
    assert.equal(isStaffDashboardPath('/college-panel/clubs'), true);
    assert.equal(isStaffDashboardPath('/club/dashboard'), true);
    assert.equal(isStaffDashboardPath('/colleges'), false);
    assert.equal(isStaffDashboardPath('/college-blocked'), false);
    assert.equal(getDashboardPathForRole('COLLEGE_ADMIN'), '/college-panel/dashboard');
    assert.equal(getDashboardPathForRole('CLUB_COORDINATOR'), '/club/dashboard');
});
