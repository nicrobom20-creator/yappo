import { useState, type FormEvent } from "react";
import { GoldButton } from "./World";

export function AccountFields({
  loginMode,
  optional,
  busy,
  onSubmit,
}: {
  loginMode: boolean;
  optional: boolean;
  busy: boolean;
  onSubmit: (fields: { email: string; password: string; name: string }) => void;
}) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [name, setName] = useState("");

  function submit(event: FormEvent) {
    event.preventDefault();
    onSubmit({ email: email.trim(), password, name: name.trim() });
  }

  return (
    <form className="grid gap-2" onSubmit={submit} autoComplete="on">
      <label className="text-xs text-cream/60" htmlFor="yappo-email">
        {optional ? "Почта, если хочешь привязать" : "Почта"}
      </label>
      <input
        id="yappo-email"
        name="email"
        className="field"
        type="email"
        inputMode="email"
        autoComplete="email"
        autoCapitalize="none"
        autoCorrect="off"
        spellCheck={false}
        enterKeyHint="next"
        placeholder="name@example.com"
        value={email}
        onChange={(event) => setEmail(event.target.value)}
      />
      <label className="text-xs text-cream/60" htmlFor="yappo-password">Пароль</label>
      <input
        id="yappo-password"
        name="password"
        className="field"
        type="password"
        autoComplete={loginMode ? "current-password" : "new-password"}
        autoCapitalize="none"
        autoCorrect="off"
        spellCheck={false}
        enterKeyHint={loginMode ? "done" : "next"}
        placeholder="От 8 символов"
        value={password}
        onChange={(event) => setPassword(event.target.value)}
      />
      {!loginMode && !optional && (
        <>
          <label className="text-xs text-cream/60" htmlFor="yappo-name">Имя</label>
          <input
            id="yappo-name"
            name="name"
            className="field"
            type="text"
            autoComplete="name"
            enterKeyHint="done"
            placeholder="Как к тебе обращаться"
            value={name}
            onChange={(event) => setName(event.target.value)}
          />
        </>
      )}
      <GoldButton type="submit" disabled={busy || !email.trim() || password.length < 8}>
        {loginMode ? "Войти" : optional ? "Привязать почту" : "Создать аккаунт"}
      </GoldButton>
    </form>
  );
}
