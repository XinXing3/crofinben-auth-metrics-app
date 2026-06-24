import { createRouter, createWebHistory } from 'vue-router';
import AdminUsersView from '../views/AdminUsersView.vue';
import DataPoolView from '../views/DataPoolView.vue';
import LeaderboardHomeView from '../views/LeaderboardHomeView.vue';
import LoginView from '../views/LoginView.vue';
import ProfileView from '../views/ProfileView.vue';
import RegisterView from '../views/RegisterView.vue';
import ResetPasswordView from '../views/ResetPasswordView.vue';
import WorkbenchView from '../views/WorkbenchView.vue';

const routes = [
  {
    path: '/',
    name: 'Home',
    redirect: '/leaderboards',
  },
  {
    path: '/leaderboards',
    name: 'Leaderboards',
    component: WorkbenchView,
  },
  {
    path: '/dashboard',
    redirect: '/leaderboards',
  },
  {
    path: '/leaderboards/:id',
    name: 'LeaderboardHome',
    component: LeaderboardHomeView,
  },
  {
    path: '/login',
    name: 'Login',
    component: LoginView,
  },
  {
    path: '/reset-password',
    name: 'ResetPassword',
    component: ResetPasswordView,
  },
  {
    path: '/register',
    name: 'Register',
    component: RegisterView,
  },
  {
    path: '/profile',
    name: 'Profile',
    component: ProfileView,
  },
  {
    path: '/admin/users',
    name: 'AdminUsers',
    component: AdminUsersView,
  },
  {
    path: '/data-pool',
    name: 'DataPool',
    component: DataPoolView,
  },
];

const router = createRouter({
  history: createWebHistory(process.env.BASE_URL),
  routes,
});

export default router;
