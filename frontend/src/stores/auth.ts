import { defineStore } from 'pinia';
import { ref } from 'vue';
import axios from 'axios';

export const useAuthStore = defineStore('auth', () => {
    const user = ref(null);
    const isAuthenticated = ref(false);

    const register = async (userData) => {
        try {
            const response = await axios.post('/api/auth/register', userData);
            user.value = response.data.user;
            isAuthenticated.value = true;
        } catch (error) {
            throw new Error(error.response.data.message || 'Registration failed');
        }
    };

    const login = async (credentials) => {
        try {
            const response = await axios.post('/api/auth/login', credentials);
            user.value = response.data.user;
            isAuthenticated.value = true;
        } catch (error) {
            throw new Error(error.response.data.message || 'Login failed');
        }
    };

    const logout = async () => {
        try {
            await axios.post('/api/auth/logout');
            user.value = null;
            isAuthenticated.value = false;
        } catch (error) {
            throw new Error(error.response.data.message || 'Logout failed');
        }
    };

    const fetchUser = async () => {
        try {
            const response = await axios.get('/api/auth/user');
            user.value = response.data.user;
            isAuthenticated.value = true;
        } catch (error) {
            user.value = null;
            isAuthenticated.value = false;
        }
    };

    return {
        user,
        isAuthenticated,
        register,
        login,
        logout,
        fetchUser,
    };
});