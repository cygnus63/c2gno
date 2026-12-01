// Admin-modal markup shared by app.js and exhibition.js. Pure template functions.
// `copy` is the page's current-language copy object (needs fieldEmail, fieldPassword, adminSignIn).

export function loginFormHtml(copy) {
  return `
      <form id="admin-login-form" class="admin-form">
        <div class="admin-form-row">
          <div class="admin-field">
            <label class="admin-field-label" for="admin-login-email">${copy.fieldEmail}</label>
            <input id="admin-login-email" class="admin-field-input" name="email" type="email" placeholder="admin@example.com" autocomplete="email" required />
          </div>
        </div>
        <div class="admin-form-row">
          <div class="admin-field">
            <label class="admin-field-label" for="admin-login-password">${copy.fieldPassword}</label>
            <input id="admin-login-password" class="admin-field-input" name="password" type="password" placeholder="••••••••" autocomplete="current-password" required />
          </div>
        </div>
        <div class="admin-form-actions">
          <button type="submit" class="admin-btn-primary">${copy.adminSignIn}</button>
        </div>
      </form>
    `;
}
