import axios from 'axios'

const apiClient = axios.create({
  headers: {
    'Content-Type': 'application/json',
  },
})

// Global interceptor to extract clean error messages from server response
apiClient.interceptors.response.use(
  (response) => response,
  (error) => {
    const serverMessage = error.response?.data?.error
    const customError = new Error(serverMessage || error.message || 'An unexpected error occurred')
    return Promise.reject(customError)
  }
)

export default apiClient
