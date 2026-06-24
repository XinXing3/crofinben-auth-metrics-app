import axios from 'axios';

export const register = async (userData) => {
    const response = await axios.post(`/auth/register`, userData);
    return response.data;
};

export const login = async (credentials) => {
    const response = await axios.post(`/auth/login`, credentials);
    return response.data;
};

export const logout = async () => {
    const response = await axios.post(`/auth/logout`);
    return response.data;
};

export const getMe = async () => {
    const response = await axios.get(`/auth/me`);
    return response.data;
};
