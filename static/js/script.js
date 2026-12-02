document.addEventListener("DOMContentLoaded", () => {
  // Toggle employer company name field on registration page
  const roleInputs = document.querySelectorAll('input[name="role"]');
  const companyField = document.getElementById("companyNameGroup");
  if (roleInputs.length && companyField) {
    const syncCompanyVisibility = () => {
      const selected = document.querySelector('input[name="role"]:checked');
      if (selected && selected.value === "employer") {
        companyField.classList.remove("d-none");
      } else {
        companyField.classList.add("d-none");
      }
    };
    roleInputs.forEach((input) =>
      input.addEventListener("change", syncCompanyVisibility)
    );
    syncCompanyVisibility();
  }

  // Confirm destructive deletions cleanly
  document.querySelectorAll("form[data-confirm]").forEach((form) => {
    form.addEventListener("submit", (event) => {
      const msg = form.getAttribute("data-confirm");
      if (msg && !window.confirm(msg)) {
        event.preventDefault();
      }
    });
  });

  // Validate resume file size client-side (5 MB max)
  document.querySelectorAll('input[type="file"][name="resume"]').forEach((input) => {
    input.addEventListener("change", () => {
      const file = input.files[0];
      if (!file) return;
      const maxSize = 5 * 1024 * 1024;
      if (file.size > maxSize) {
        alert("Resume file size must be 5 MB or less.");
        input.value = "";
      }
    });
  });
});
