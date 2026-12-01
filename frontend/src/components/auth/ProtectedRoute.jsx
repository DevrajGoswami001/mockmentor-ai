import { Navigate } from "react-router-dom";
import Loader from "../common/Loader.jsx";
import useAuth from "../../hooks/useAuth.js";

export default function ProtectedRoute({ children }) {
  const { token, loading } = useAuth();

  if (loading) {
    return <Loader message="Checking your session..." fullScreen />;
  }
  if (!token) {
    return <Navigate to="/login" replace />;
  }
  return children;
}
