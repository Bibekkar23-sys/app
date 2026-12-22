
const express = require("express");
const cors = require("cors");

const app = express();

app.use(cors());
app.use(express.json());
app.use("/videos", express.static("videos"));

let downloads = [];

// Save downloaded video information
app.post("/api/downloads", (req, res) => {

    const { title, videoUrl } = req.body;

    const video = {
        id: Date.now(),
        title: title,
        videoUrl: videoUrl,
        downloadedAt: new Date()
    };

    downloads.push(video);

    res.json({
        success: true,
        message: "Video added to downloads",
        video: video
    });

});

// Get downloaded videos
app.get("/api/downloads", (req, res) => {

    res.json(downloads);

});

app.listen(3000, () => {
    console.log("Server running on port 3000");
});
s