import axios from 'axios';

export const getAdminUsers = async () => {
    const response = await axios.get('/admin/users/');
    return response.data;
};

export const deleteAdminUser = async (userId) => {
    const response = await axios.delete(`/admin/users/${userId}`);
    return response.data;
};
