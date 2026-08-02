import { Link, useNavigate } from "react-router-dom";
import { getToken, setToken } from "../api";

export default function NavBar() {
  const navigate = useNavigate();
  const loggedIn = Boolean(getToken());

  function logout() {
    setToken("");
    navigate("/");
  }

  if (!loggedIn) return null;

  return (
    <nav className="nav">
      <Link to="/queue">Review Queue</Link>
      <Link to="/dashboard">Pipeline Dashboard</Link>
      <Link to="/chat">Copilot Chat</Link>
      <button type="button" className="link-button" onClick={logout}>
        Log out
      </button>
    </nav>
  );
}
