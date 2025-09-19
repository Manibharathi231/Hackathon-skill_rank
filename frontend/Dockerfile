# ---- Stage 1: Build the React App ----
# Use a Node.js image to build the project
FROM node:18-alpine AS builder

# Set the working directory inside the container
WORKDIR /app

# Copy package.json and package-lock.json to leverage Docker cache
COPY package.json package-lock.json ./

# Install all npm dependencies
RUN npm install

# Copy the rest of the source code
COPY . .

# Build the production-ready static files. The output will be in the /app/dist folder.
RUN npm run build


# ---- Stage 2: Serve the App with Nginx ----
# Use a lightweight Nginx image for the final container
FROM nginx:1.25-alpine

# Copy the build output from the builder stage to Nginx's web server directory
COPY --from=builder /app/dist /usr/share/nginx/html

# Copy our custom Nginx configuration file
COPY nginx.conf /etc/nginx/conf.d/default.conf

# Expose port 80 (the default Nginx port)
EXPOSE 80

# The command to start the Nginx server
CMD ["nginx", "-g", "daemon off;"]