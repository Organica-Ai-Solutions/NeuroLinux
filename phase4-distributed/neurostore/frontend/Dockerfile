FROM nginx:alpine

WORKDIR /usr/share/nginx/html

# Create a simple HTML file
RUN echo '<!DOCTYPE html>\n\
<html>\n\
<head>\n\
  <meta charset="utf-8">\n\
  <meta name="viewport" content="width=device-width, initial-scale=1">\n\
  <title>NeuroStore</title>\n\
  <style>\n\
    body { font-family: Arial, sans-serif; margin: 0; padding: 20px; color: #333; }\n\
    .container { max-width: 800px; margin: 0 auto; }\n\
    header { background: #27ae60; color: white; padding: 20px; margin-bottom: 20px; }\n\
    h1 { margin: 0; }\n\
    .card { border: 1px solid #ddd; padding: 20px; margin-bottom: 20px; border-radius: 4px; }\n\
    .package-list { list-style: none; padding: 0; }\n\
    .package-item { border: 1px solid #eee; padding: 15px; margin-bottom: 10px; border-radius: 4px; }\n\
    .package-name { font-weight: bold; }\n\
    .package-version { color: #777; margin-left: 10px; }\n\
    .package-description { margin-top: 5px; }\n\
    .search-box { padding: 10px; width: 100%; margin-bottom: 20px; box-sizing: border-box; }\n\
  </style>\n\
</head>\n\
<body>\n\
  <div class="container">\n\
    <header>\n\
      <h1>NeuroStore Package Registry</h1>\n\
    </header>\n\
    \n\
    <div class="card">\n\
      <h2>Browse and Manage NeuroLinux Agent Packages</h2>\n\
      <p>Search, download, and publish cognitive agent packages for your NeuroLinux deployment.</p>\n\
      <input type="text" class="search-box" placeholder="Search packages...">\n\
    </div>\n\
    \n\
    <ul class="package-list">\n\
      <li class="package-item">\n\
        <span class="package-name">vision-agent</span>\n\
        <span class="package-version">v1.2.3</span>\n\
        <p class="package-description">Computer vision processing agent with object recognition capabilities.</p>\n\
      </li>\n\
      <li class="package-item">\n\
        <span class="package-name">nlp-agent</span>\n\
        <span class="package-version">v2.0.1</span>\n\
        <p class="package-description">Natural language processing agent for text analysis and generation.</p>\n\
      </li>\n\
      <li class="package-item">\n\
        <span class="package-name">reasoning-agent</span>\n\
        <span class="package-version">v0.9.5</span>\n\
        <p class="package-description">Logical reasoning and decision making agent.</p>\n\
      </li>\n\
      <li class="package-item">\n\
        <span class="package-name">sensor-fusion</span>\n\
        <span class="package-version">v1.1.0</span>\n\
        <p class="package-description">Sensor data fusion and processing agent.</p>\n\
      </li>\n\
    </ul>\n\
  </div>\n\
</body>\n\
</html>' > index.html

EXPOSE 80

CMD ["nginx", "-g", "daemon off;"]