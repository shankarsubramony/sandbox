import { FormEvent, useState } from "react";
import { useNavigate } from "react-router-dom";
import { login } from "../api";

export default function LoginPage() {
  const navigate = useNavigate();
  const [error, setError] = useState("");

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    const form = new FormData(e.target as HTMLFormElement);
    try {
      await login(String(form.get("username")), String(form.get("password")));
      navigate("/queue");
    } catch {
      setError("Invalid credentials");
    }
  }

  return (
    <div className="page">
      <h1>Pharmacist Login</h1>
      <form onSubmit={onSubmit}>
        <label>
          Username
          <input name="username" defaultValue="pharmacist" />
        </label>
        <label>
          Password
          <input name="password" type="password" defaultValue="pharmacist" />
        </label>
        {error && <p className="error">{error}</p>}
        <button type="submit">Sign in</button>
      </form>
    </div>
  );
}
