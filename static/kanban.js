// ================= Kanban.js =================

// Wait for the DOM to load
document.addEventListener("DOMContentLoaded", () => {
  // List of Kanban column IDs
  const columns = ["todo", "inprogress", "done"];

  columns.forEach(status => {
    const el = document.getElementById(status);

    if (el) {
      new Sortable(el, {
        group: "shared",         // Allow dragging between columns
        animation: 200,          // Smooth animation
        ghostClass: "drag-ghost",// Style for ghost element during drag
        onEnd: evt => {
          const taskId = evt.item.dataset.id;
          const newStatus = evt.to.dataset.status;

          if (taskId && newStatus) {
            updateTaskStatus(taskId, newStatus);
          }
        }
      });
    }
  });
});

// ================= AJAX: Update Task Status =================
function updateTaskStatus(taskId, newStatus) {
  fetch("/update_task_status", {
    method: "POST",
    headers: {
      "Content-Type": "application/json"
    },
    body: JSON.stringify({ task_id: taskId, status: newStatus })
  })
  .then(response => response.json())
  .then(data => {
    if (data.success) {
      console.log(`✅ Task ${taskId} updated to "${newStatus}"`);
    } else {
      console.error(`❌ Failed to update task ${taskId}`);
      alert("Failed to update task status!");
    }
  })
  .catch(err => {
    console.error("⚠️ Error updating task:", err);
    alert("Error updating task. Please try again.");
  });
}
