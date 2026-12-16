package com.cinematch.mapreduce;

import java.io.BufferedReader;
import java.io.FileReader;
import java.io.IOException;
import java.util.HashSet;
import java.util.Set;

import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.io.IntWritable;
import org.apache.hadoop.io.LongWritable;
import org.apache.hadoop.io.Text;
import org.apache.hadoop.mapreduce.Mapper;

/**
 * Job 1 Mapper: Parses MovieLens CSV lines (userId,movieId,rating,timestamp)
 * and emits (userId, "movieId,rating") records.
 */
public class RatingsMapper extends Mapper<LongWritable, Text, IntWritable, Text> {

    private final IntWritable outUserId = new IntWritable();
    private final Text outMovieRating = new Text();
    private Set<Integer> allowedMovies = null;

    @Override
    protected void setup(Context context) throws IOException {
        Configuration conf = context.getConfiguration();
        String allowedPath = conf.get("cinematch.allowed.movies.file", "").trim();
        if (!allowedPath.isEmpty()) {
            allowedMovies = new HashSet<>();
            try (BufferedReader reader = new BufferedReader(new FileReader(allowedPath))) {
                String line;
                while ((line = reader.readLine()) != null) {
                    String trimmed = line.trim();
                    if (!trimmed.isEmpty()) {
                        try {
                            allowedMovies.add(Integer.parseInt(trimmed));
                        } catch (NumberFormatException ignored) {
                            // Ignore non-numeric lines
                        }
                    }
                }
            }
        }
    }

    @Override
    protected void map(LongWritable key, Text value, Context context)
            throws IOException, InterruptedException {
        String line = value.toString().trim();
        if (line.isEmpty()) {
            return;
        }
        String[] parts = line.split(",");
        if (parts.length < 3 || "userid".equalsIgnoreCase(parts[0])) {
            return;
        }

        int userId;
        int movieId;
        double rating;
        try {
            userId = Integer.parseInt(parts[0].trim());
            movieId = Integer.parseInt(parts[1].trim());
            rating = Double.parseDouble(parts[2].trim());
        } catch (NumberFormatException e) {
            return;
        }

        if (userId <= 0 || movieId <= 0 || rating <= 0.0 || rating > 5.0) {
            return;
        }
        if (allowedMovies != null && !allowedMovies.contains(movieId)) {
            return;
        }

        outUserId.set(userId);
        outMovieRating.set(movieId + "," + rating);
        context.write(outUserId, outMovieRating);
    }
}
