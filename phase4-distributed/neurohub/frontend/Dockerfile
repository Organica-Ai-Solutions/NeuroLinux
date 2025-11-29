FROM nginx:alpine

WORKDIR /usr/share/nginx/html

# Create a simple HTML file
RUN echo '<!DOCTYPE html>\n\
<html>\n\
<head>\n\
  <meta charset="utf-8">\n\
  <meta name="viewport" content="width=device-width, initial-scale=1">\n\
  <title>NeuroHub</title>\n\
  <style>\n\
    body { font-family: Arial, sans-serif; margin: 0; padding: 20px; color: #333; }\n\
    .container { max-width: 800px; margin: 0 auto; }\n\
    header { background: #2c3e50; color: white; padding: 20px; margin-bottom: 20px; }\n\
    h1 { margin: 0; }\n\
    .card { border: 1px solid #ddd; padding: 20px; margin-bottom: 20px; border-radius: 4px; }\n\
    .dashboard { display: grid; grid-template-columns: repeat(auto-fill, minmax(250px, 1fr)); gap: 20px; }\n\
    .stat { background: #f8f9fa; padding: 15px; border-radius: 4px; text-align: center; }\n\
    .stat h3 { margin-top: 0; }\n\
    .stat p { font-size: 24px; font-weight: bold; margin-bottom: 0; }\n\
  </style>\n\
</head>\n\
<body>\n\
  <div class="container">\n\
    <header>\n\
      <h1>NeuroHub Dashboard</h1>\n\
    </header>\n\
    \n\
    <div class="card">\n\
      <h2>Welcome to NeuroLinux Distributed System</h2>\n\
      <p>This dashboard provides management and monitoring capabilities for your NeuroLinux deployment.</p>\n\
    </div>\n\
    \n\
    <div class="dashboard">\n\
      <div class="stat">\n\
        <h3>Active Devices</h3>\n\
        <p>24</p>\n\
      </div>\n\
      <div class="stat">\n\
        <h3>Agents</h3>\n\
        <p>86</p>\n\
      </div>\n\
      <div class="stat">\n\
        <h3>Updates Available</h3>\n\
        <p>3</p>\n\
      </div>\n\
      <div class="stat">\n\
        <h3>System Health</h3>\n\
        <p>98%</p>\n\
      </div>\n\
    </div>\n\
  </div>\n\
</body>\n\
</html>' > index.html

EXPOSE 80

CMD ["nginx", "-g", "daemon off;"]